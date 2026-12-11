"""In-Vehicle Driver Terminal & Public Cross-Company Verification routes."""

from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_db
from app.schemas.assignment import AssignmentCreate
from app.schemas.journey import JourneyCreate, JourneyEnd, JourneyStart
from app.schemas.sensor import GpsReadingCreate
from app.schemas.violation import ViolationCreate
from app.services import (
    alert_service,
    driver_service,
    gps_service,
    journey_service,
    vehicle_service,
    violation_service,
)
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_

router = APIRouter(prefix="/terminal", tags=["terminal"])


class DriverScanBindRequest(BaseModel):
    driver_identifier: str = Field(min_length=2, max_length=60)
    vehicle_registration: str = Field(min_length=2, max_length=30)
    start_location: str = Field(default="In-Vehicle Terminal", max_length=255)


class TerminalAlcoholRequest(BaseModel):
    driver_id: int
    journey_id: int
    result: str = Field(pattern="^(pass|failed|inconclusive|not_completed)$")
    raw_reading: float | None = 0.02
    notes: str = ""


class TerminalStartRequest(BaseModel):
    journey_id: int
    start_location: str = Field(default="In-Vehicle Terminal", max_length=255)


class TerminalViolationRequest(BaseModel):
    driver_id: int
    vehicle_id: int
    journey_id: int
    violation_type: str
    severity: str = "major"
    confidence: float = 0.92
    source: str = "camera"
    description: str = ""


class TerminalFinishRequest(BaseModel):
    journey_id: int
    opening_driver_code: str
    closing_driver_identifier: str
    end_location: str = Field(default="Destination", max_length=255)
    simulated_distance_km: float | None = None


def _resolve_driver(db: Session, identifier: str) -> models.Driver:
    cleaned = identifier.strip().upper()
    driver = db.scalar(select(models.Driver).where(models.Driver.driver_code == cleaned))
    if driver is None:
        driver = driver_service.get_by_license(db, cleaned)
    if driver is None:
        raise NotFoundError("Driver", identifier)
    return driver


@router.get("/vehicles")
def list_terminal_vehicles(db: Session = Depends(get_db)):
    vehicles = vehicle_service.list_vehicles(db)
    return [
        {
            "id": v.id,
            "vehicle_code": v.vehicle_code,
            "registration_number": v.registration_number,
            "make": v.make,
            "model": v.model,
            "status": v.status,
        }
        for v in vehicles
    ]


@router.post("/bind-and-init")
def bind_driver_and_init_journey(payload: DriverScanBindRequest, db: Session = Depends(get_db)):
    try:
        driver = _resolve_driver(db, payload.driver_identifier)
        vehicle = vehicle_service.get_by_registration(db, payload.vehicle_registration)
        if vehicle is None:
            vehicle = db.scalar(
                select(models.Vehicle).where(
                    models.Vehicle.vehicle_code == payload.vehicle_registration.strip().upper()
                )
            )
        if vehicle is None:
            raise NotFoundError("Vehicle", payload.vehicle_registration)

        open_assignments = vehicle_service.list_assignments(db, vehicle_id=vehicle.id, active_only=True)
        if open_assignments:
            existing = open_assignments[0]
            if existing.driver_id != driver.id:
                raise ConflictError(
                    f"Vehicle {vehicle.registration_number} is currently bound to another driver."
                )
            assignment = existing
        else:
            assignment = vehicle_service.assign_driver(
                db,
                AssignmentCreate(
                    driver_id=driver.id,
                    vehicle_id=vehicle.id,
                    assigned_from=date.today(),
                    notes="Bound via In-Vehicle Driver Terminal ID scan",
                ),
            )

        journey = journey_service.create_journey(
            db,
            JourneyCreate(
                driver_id=driver.id,
                vehicle_id=vehicle.id,
                start_location=payload.start_location,
            ),
        )
        journey = journey_service.start_pre_checks(db, journey.id)
        profile = driver_service.get_driver_profile(db, driver_id=driver.id)

        return {
            "driver": {
                "id": driver.id,
                "driver_code": driver.driver_code,
                "full_name": driver.full_name,
                "license_number": driver.license_number,
                "total_km": driver.total_km,
                "current_score": profile["current_score"],
            },
            "vehicle": {
                "id": vehicle.id,
                "vehicle_code": vehicle.vehicle_code,
                "registration_number": vehicle.registration_number,
                "make": vehicle.make,
                "model": vehicle.model,
            },
            "assignment_id": assignment.id,
            "journey_id": journey.id,
            "journey_status": journey.status,
        }
    except (NotFoundError, ConflictError, ValidationError_, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 409 if isinstance(exc, ConflictError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/alcohol-screening")
def record_terminal_alcohol_screening(payload: TerminalAlcoholRequest, db: Session = Depends(get_db)):
    screening = models.AlcoholScreening(
        driver_id=payload.driver_id,
        journey_id=payload.journey_id,
        device_id="in-vehicle-mq3-terminal",
        is_simulation=True,
        raw_reading=payload.raw_reading,
        result=payload.result,
        warmup_ok=True,
        calibrated=True,
        sample_count=3,
        notes=payload.notes,
    )
    db.add(screening)
    db.commit()
    db.refresh(screening)
    return {"id": screening.id, "result": screening.result, "raw_reading": screening.raw_reading}


@router.post("/start-journey")
def terminal_start_journey(payload: TerminalStartRequest, db: Session = Depends(get_db)):
    try:
        journey = journey_service.start_journey(
            db, payload.journey_id, JourneyStart(start_location=payload.start_location)
        )
        alerts = alert_service.list_owner_alerts(db, journey_id=journey.id)
        return {
            "journey_id": journey.id,
            "status": journey.status,
            "started_at": journey.started_at,
            "owner_alerts_count": len(alerts),
            "latest_alert": alerts[0].message if alerts else None,
        }
    except (NotFoundError, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/violation")
def terminal_record_violation(payload: TerminalViolationRequest, db: Session = Depends(get_db)):
    try:
        v = violation_service.record_violation(
            db,
            ViolationCreate(
                driver_id=payload.driver_id,
                vehicle_id=payload.vehicle_id,
                journey_id=payload.journey_id,
                violation_type=payload.violation_type,
                severity=payload.severity,
                confidence=payload.confidence,
                source=payload.source,
                description=payload.description,
            ),
        )
        profile = driver_service.get_driver_profile(db, driver_id=payload.driver_id)
        return {
            "violation_id": v.id,
            "violation_type": v.violation_type,
            "severity": v.severity,
            "updated_score": profile["current_score"],
        }
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/periodic-alcohol-missed")
def terminal_periodic_alcohol_missed(journey_id: int, db: Session = Depends(get_db)):
    journey = journey_service.get_by_id(db, journey_id)
    driver = journey.driver
    vehicle = journey.vehicle
    msg = (
        f"Periodic alcohol check skipped/missed on active journey #{journey.id} "
        f"by driver {driver.driver_code if driver else journey.driver_id} "
        f"(vehicle {vehicle.registration_number if vehicle else journey.vehicle_id})."
    )
    alert = alert_service.create_owner_alert(
        db,
        driver_id=journey.driver_id,
        vehicle_id=journey.vehicle_id,
        journey_id=journey.id,
        alert_type="periodic_alcohol_missed",
        severity="high",
        message=msg,
    )
    db.commit()
    return {"alert_id": alert.id, "message": alert.message}


@router.post("/finish-and-logout")
def terminal_finish_and_logout(payload: TerminalFinishRequest, db: Session = Depends(get_db)):
    try:
        closing_driver = _resolve_driver(db, payload.closing_driver_identifier)
        if closing_driver.driver_code != payload.opening_driver_code.strip().upper():
            raise HTTPException(
                status_code=422,
                detail=(
                    f"ID mismatch: opening ID was {payload.opening_driver_code}, "
                    f"but closing ID scanned is {closing_driver.driver_code}."
                ),
            )

        journey = journey_service.get_by_id(db, payload.journey_id)
        if payload.simulated_distance_km and payload.simulated_distance_km > 0:
            deg_lat = payload.simulated_distance_km / 111.32
            gps_service.record_gps_point(
                db,
                GpsReadingCreate(
                    journey_id=journey.id,
                    latitude=9.9312,
                    longitude=76.2673,
                    speed_kmh=55.0,
                    satellites=9,
                    is_simulation=True,
                ),
            )
            gps_service.record_gps_point(
                db,
                GpsReadingCreate(
                    journey_id=journey.id,
                    latitude=9.9312 + deg_lat,
                    longitude=76.2673,
                    speed_kmh=58.0,
                    satellites=9,
                    is_simulation=True,
                ),
            )

        ended = journey_service.end_journey(
            db,
            journey.id,
            JourneyEnd(end_location=payload.end_location, status="completed"),
        )
        profile = driver_service.get_driver_profile(db, driver_id=closing_driver.id)
        return {
            "verified": True,
            "driver_code": closing_driver.driver_code,
            "full_name": closing_driver.full_name,
            "trip_distance_km": ended.distance_km,
            "total_km": profile["total_km"],
            "final_score": profile["current_score"],
            "logged_out_at": datetime.utcnow().isoformat(),
        }
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/verify-driver")
def public_verify_driver(query: str, db: Session = Depends(get_db)):
    try:
        driver = _resolve_driver(db, query)
        return driver_service.get_driver_profile(db, driver_id=driver.id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
