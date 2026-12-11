"""Violation recording, scoring deductions, owner alerts, and verification."""

from datetime import date, datetime
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.violation import ViolationCreate, ViolationUpdate
from app.services import alert_service
from app.services.errors import NotFoundError, ValidationError_

BASE_SCORE = 100.0
SEVERITY_PENALTIES: dict[str, float] = {
    "minor": 5.0,
    "major": 15.0,
    "critical": 25.0,
}


def calculate_driver_score(db: Session, driver_id: int) -> tuple[float, int, int, dict[str, float]]:
    violations = list(db.scalars(select(models.Violation).where(models.Violation.driver_id == driver_id)))
    deductions_by_type: dict[str, float] = {}
    total_penalty = 0.0
    critical_flags = 0

    for v in violations:
        if v.verification_status == "rejected":
            continue
        penalty = SEVERITY_PENALTIES.get(v.severity, 5.0)
        total_penalty += penalty
        deductions_by_type[v.violation_type] = deductions_by_type.get(v.violation_type, 0.0) + penalty
        if v.severity == "critical":
            critical_flags += 1

    score = max(0.0, min(BASE_SCORE, round(BASE_SCORE - total_penalty, 2)))
    return score, len(violations), critical_flags, deductions_by_type


def _sync_safety_score(db: Session, driver_id: int) -> models.SafetyScore:
    score, total_violations, critical_flags, breakdown = calculate_driver_score(db, driver_id)
    today = date.today()
    snapshot = models.SafetyScore(
        driver_id=driver_id,
        score=score,
        period_start=today,
        period_end=today,
        total_violations=total_violations,
        critical_flags=critical_flags,
        component_breakdown=json.dumps(breakdown),
    )
    db.add(snapshot)
    db.flush()
    return snapshot


def get_by_id(db: Session, violation_id: int) -> models.Violation:
    violation = db.get(models.Violation, violation_id)
    if violation is None:
        raise NotFoundError("Violation", violation_id)
    return violation


def list_violations(db: Session, driver_id: int | None = None, vehicle_id: int | None = None,
                    journey_id: int | None = None, verification_status: str | None = None,
                    violation_type: str | None = None) -> list[models.Violation]:
    stmt = select(models.Violation).order_by(models.Violation.occurred_at.desc())
    if driver_id is not None:
        stmt = stmt.where(models.Violation.driver_id == driver_id)
    if vehicle_id is not None:
        stmt = stmt.where(models.Violation.vehicle_id == vehicle_id)
    if journey_id is not None:
        stmt = stmt.where(models.Violation.journey_id == journey_id)
    if verification_status:
        stmt = stmt.where(models.Violation.verification_status == verification_status)
    if violation_type:
        stmt = stmt.where(models.Violation.violation_type == violation_type)
    return list(db.scalars(stmt))


def record_violation(db: Session, payload: ViolationCreate,
                     occurred_at: datetime | None = None) -> models.Violation:
    driver = db.get(models.Driver, payload.driver_id)
    if driver is None:
        raise NotFoundError("Driver", payload.driver_id)
    vehicle = db.get(models.Vehicle, payload.vehicle_id)
    if vehicle is None:
        raise NotFoundError("Vehicle", payload.vehicle_id)

    if payload.journey_id is not None:
        journey = db.get(models.Journey, payload.journey_id)
        if journey is None:
            raise NotFoundError("Journey", payload.journey_id)
        if journey.driver_id != payload.driver_id or journey.vehicle_id != payload.vehicle_id:
            raise ValidationError_(
                "Journey does not belong to this driver/vehicle combination"
            )

    violation = models.Violation(
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        journey_id=payload.journey_id,
        violation_type=payload.violation_type,
        severity=payload.severity,
        confidence=payload.confidence,
        verification_status="pending",
        source=payload.source,
        description=payload.description,
        occurred_at=occurred_at or datetime.utcnow(),
    )
    db.add(violation)
    db.flush()

    snapshot = _sync_safety_score(db, payload.driver_id)
    alert_service.create_owner_alert(
        db,
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        journey_id=payload.journey_id,
        alert_type="violation_detected",
        severity="critical" if payload.severity == "critical" else "high",
        message=(
            f"Violation '{payload.violation_type}' ({payload.severity}) recorded for driver "
            f"{driver.driver_code} on vehicle {vehicle.registration_number}. "
            f"Updated score: {snapshot.score}/100."
        ),
    )
    db.commit()
    db.refresh(violation)
    return violation


def update_verification(db: Session, violation_id: int, payload: ViolationUpdate) -> models.Violation:
    violation = get_by_id(db, violation_id)
    data = payload.model_dump(exclude_unset=True)
    if "verification_status" in data:
        new_status = data.pop("verification_status")
        if new_status not in ("pending", "verified", "rejected", "uncertain"):
            raise ValidationError_("invalid verification status")
        violation.verification_status = new_status
    if "description" in data and data["description"] is not None:
        violation.description = data["description"]
    _sync_safety_score(db, violation.driver_id)
    db.commit()
    db.refresh(violation)
    return violation
