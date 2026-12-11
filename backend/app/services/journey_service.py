"""Journey lifecycle: create -> pre_checks -> start -> end, with an
append-only event trail, owner alerts, 2-hour alcohol timer checks, and
mileage/assignment updates."""

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.journey import JourneyCreate, JourneyEnd, JourneyStart
from app.services import alert_service, gps_service, screening_service, vehicle_service
from app.services.errors import InvalidTransitionError, NotFoundError, ValidationError_

PERIODIC_ALCOHOL_INTERVAL = timedelta(hours=2)

VALID_TRANSITIONS: dict[str, set[str]] = {
    "scheduled": {"pre_checks", "aborted"},
    "pre_checks": {"in_progress", "aborted"},
    "in_progress": {"completed", "aborted"},
    "completed": set(),
    "aborted": set(),
}


def _log_event(db: Session, journey_id: int, event_type: str, detail: str = "") -> models.JourneyEvent:
    event = models.JourneyEvent(journey_id=journey_id, event_type=event_type, detail=detail)
    db.add(event)
    return event


def get_by_id(db: Session, journey_id: int) -> models.Journey:
    journey = db.get(models.Journey, journey_id)
    if journey is None:
        raise NotFoundError("Journey", journey_id)
    return journey


def list_journeys(db: Session, driver_id: int | None = None, vehicle_id: int | None = None,
                  status: str | None = None) -> list[models.Journey]:
    stmt = select(models.Journey).order_by(models.Journey.id.desc())
    if driver_id is not None:
        stmt = stmt.where(models.Journey.driver_id == driver_id)
    if vehicle_id is not None:
        stmt = stmt.where(models.Journey.vehicle_id == vehicle_id)
    if status:
        stmt = stmt.where(models.Journey.status == status)
    return list(db.scalars(stmt))


def create_journey(db: Session, payload: JourneyCreate) -> models.Journey:
    driver = db.get(models.Driver, payload.driver_id)
    if driver is None:
        raise NotFoundError("Driver", payload.driver_id)
    vehicle = vehicle_service.get_by_id(db, payload.vehicle_id)

    active = db.scalar(
        select(models.VehicleAssignment)
        .where(models.VehicleAssignment.driver_id == payload.driver_id)
        .where(models.VehicleAssignment.vehicle_id == payload.vehicle_id)
        .where(models.VehicleAssignment.assigned_to.is_(None))
    )
    if active is None:
        raise ValidationError_(
            f"Driver {driver.driver_code} does not have an active assignment for "
            f"vehicle {vehicle.vehicle_code}. Create the assignment first."
        )

    journey = models.Journey(
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        start_location=payload.start_location,
        status="scheduled",
    )
    db.add(journey)
    db.commit()
    _log_event(db, journey.id, "created", f"journey scheduled for {driver.driver_code}/{vehicle.vehicle_code}")
    db.commit()
    db.refresh(journey)
    return journey


def _transition(db: Session, journey: models.Journey, target: str) -> models.Journey:
    allowed = VALID_TRANSITIONS[journey.status]
    if target not in allowed:
        raise InvalidTransitionError(
            f"Journey {journey.id} cannot move from '{journey.status}' to '{target}'"
        )
    journey.status = target
    return journey


def start_pre_checks(db: Session, journey_id: int) -> models.Journey:
    journey = get_by_id(db, journey_id)
    _transition(db, journey, "pre_checks")
    _log_event(db, journey.id, "pre_checks_started")
    db.commit()
    db.refresh(journey)
    return journey


def start_journey(db: Session, journey_id: int, payload: JourneyStart) -> models.Journey:
    journey = get_by_id(db, journey_id)
    allowed, reason = screening_service.journey_screening_allows_start(db, journey_id)
    _transition(db, journey, "in_progress")
    journey.started_at = datetime.utcnow()
    if payload.start_location:
        journey.start_location = payload.start_location

    if not allowed:
        driver = journey.driver
        vehicle = journey.vehicle
        detail = reason or "Pre-trip alcohol screening not completed or failed"
        _log_event(db, journey.id, "pre_trip_alcohol_skipped", detail)
        alert_service.create_owner_alert(
            db,
            driver_id=journey.driver_id,
            vehicle_id=journey.vehicle_id,
            journey_id=journey.id,
            alert_type="pre_trip_alcohol_skipped",
            severity="high",
            message=(
                f"Driver {driver.driver_code if driver else journey.driver_id} started journey "
                f"#{journey.id} on vehicle {vehicle.registration_number if vehicle else journey.vehicle_id} "
                f"without a passed pre-trip alcohol check ({detail})."
            ),
        )
    else:
        _log_event(db, journey.id, "started", journey.start_location)

    db.commit()
    db.refresh(journey)
    return journey


def check_periodic_alcohol_timers(db: Session, now: datetime | None = None) -> list[models.OwnerAlert]:
    """Checks active journeys for 2-hour periodic alcohol screening compliance."""
    current_time = now or datetime.utcnow()
    active_journeys = list(db.scalars(select(models.Journey).where(models.Journey.status == "in_progress")))
    created_alerts: list[models.OwnerAlert] = []

    for journey in active_journeys:
        baseline = journey.started_at or journey.created_at
        latest_pass = db.scalar(
            select(models.AlcoholScreening)
            .where(models.AlcoholScreening.journey_id == journey.id)
            .where(models.AlcoholScreening.result == "pass")
            .order_by(models.AlcoholScreening.created_at.desc(), models.AlcoholScreening.id.desc())
            .limit(1)
        )
        anchor = latest_pass.created_at if latest_pass else baseline
        if current_time - anchor >= PERIODIC_ALCOHOL_INTERVAL:
            driver = journey.driver
            vehicle = journey.vehicle
            msg = (
                f"2-hour periodic alcohol check overdue/missed on active journey #{journey.id} "
                f"for driver {driver.driver_code if driver else journey.driver_id} "
                f"(vehicle {vehicle.registration_number if vehicle else journey.vehicle_id})."
            )
            _log_event(db, journey.id, "periodic_alcohol_missed", msg)
            alert = alert_service.create_owner_alert(
                db,
                driver_id=journey.driver_id,
                vehicle_id=journey.vehicle_id,
                journey_id=journey.id,
                alert_type="periodic_alcohol_missed",
                severity="high",
                message=msg,
            )
            created_alerts.append(alert)

    if created_alerts:
        db.commit()
    return created_alerts


def end_journey(db: Session, journey_id: int, payload: JourneyEnd) -> models.Journey:
    journey = get_by_id(db, journey_id)
    _transition(db, journey, payload.status)
    journey.ended_at = datetime.utcnow()
    journey.end_location = payload.end_location

    gps_km = gps_service.compute_journey_distance_km(db, journey.id)
    trip_km = gps_km
    journey.distance_km = trip_km

    driver = journey.driver
    if driver is not None and trip_km > 0:
        driver.total_km = round((driver.total_km or 0.0) + trip_km, 3)

    active_assignment = db.scalar(
        select(models.VehicleAssignment)
        .where(models.VehicleAssignment.driver_id == journey.driver_id)
        .where(models.VehicleAssignment.vehicle_id == journey.vehicle_id)
        .where(models.VehicleAssignment.assigned_to.is_(None))
    )
    if active_assignment is not None:
        active_assignment.assigned_to = date.today()
    if journey.vehicle is not None and journey.vehicle.status == "in_use":
        journey.vehicle.status = "available"

    _log_event(
        db,
        journey.id,
        f"ended_{payload.status}",
        f"{payload.end_location} (distance_km={trip_km})",
    )
    db.commit()
    db.refresh(journey)
    return journey


def list_events(db: Session, journey_id: int) -> list[models.JourneyEvent]:
    get_by_id(db, journey_id)
    return list(
        db.scalars(
            select(models.JourneyEvent)
            .where(models.JourneyEvent.journey_id == journey_id)
            .order_by(models.JourneyEvent.created_at, models.JourneyEvent.id)
        )
    )


def journey_history_entry(db: Session, journey: models.Journey) -> dict:
    driver = journey.driver
    vehicle = journey.vehicle
    latest_screening = db.scalar(
        select(models.AlcoholScreening)
        .where(models.AlcoholScreening.journey_id == journey.id)
        .order_by(models.AlcoholScreening.id.desc())
        .limit(1)
    )
    return {
        "id": journey.id,
        "driver_id": journey.driver_id,
        "vehicle_id": journey.vehicle_id,
        "driver_code": driver.driver_code if driver else None,
        "driver_name": driver.full_name if driver else None,
        "vehicle_code": vehicle.vehicle_code if vehicle else None,
        "vehicle_registration": vehicle.registration_number if vehicle else None,
        "status": journey.status,
        "started_at": journey.started_at,
        "ended_at": journey.ended_at,
        "start_location": journey.start_location,
        "end_location": journey.end_location,
        "distance_km": journey.distance_km,
        "notes": journey.notes,
        "created_at": journey.created_at,
        "latest_screening_id": latest_screening.id if latest_screening else None,
        "latest_screening_result": latest_screening.result if latest_screening else None,
        "latest_screening_is_simulation": (
            latest_screening.is_simulation if latest_screening else None
        ),
    }


def journey_history(db: Session, driver_id: int | None = None,
                    vehicle_id: int | None = None, status: str | None = None) -> list[dict]:
    journeys = list_journeys(db, driver_id=driver_id, vehicle_id=vehicle_id, status=status)
    return [journey_history_entry(db, j) for j in journeys]
