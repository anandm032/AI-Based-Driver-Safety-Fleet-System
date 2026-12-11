"""Driver CRUD and business rules.

Driver codes are generated centrally (DRV-0001 format) so every module
references drivers by the same identifier scheme.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.driver import DriverCreate, DriverUpdate
from app.services.errors import ConflictError, NotFoundError


def _normalize_license(license_number: str) -> str:
    return license_number.strip().upper()


def get_by_id(db: Session, driver_id: int) -> models.Driver:
    driver = db.get(models.Driver, driver_id)
    if driver is None:
        raise NotFoundError("Driver", driver_id)
    return driver


def get_by_license(db: Session, license_number: str) -> models.Driver | None:
    return db.scalar(
        select(models.Driver).where(models.Driver.license_number == _normalize_license(license_number))
    )


def list_drivers(db: Session, status: str | None = None) -> list[models.Driver]:
    stmt = select(models.Driver).order_by(models.Driver.id)
    if status:
        stmt = stmt.where(models.Driver.status == status)
    return list(db.scalars(stmt))


def create_driver(db: Session, payload: DriverCreate) -> models.Driver:
    license_number = _normalize_license(payload.license_number)
    if get_by_license(db, license_number) is not None:
        raise ConflictError(f"A driver with licence '{license_number}' already exists")

    next_seq = (db.scalar(select(models.Driver.id).order_by(models.Driver.id.desc()).limit(1)) or 0) + 1
    driver = models.Driver(
        driver_code=f"DRV-{next_seq:04d}",
        full_name=payload.full_name.strip(),
        license_number=license_number,
        license_expiry=payload.license_expiry,
        phone=payload.phone.strip(),
        status=payload.status,
    )
    db.add(driver)
    db.commit()
    db.refresh(driver)
    return driver


def update_driver(db: Session, driver_id: int, payload: DriverUpdate) -> models.Driver:
    driver = get_by_id(db, driver_id)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(driver, field, value)
    db.commit()
    db.refresh(driver)
    return driver


def delete_driver(db: Session, driver_id: int) -> None:
    """Soft delete: deactivate instead of removing rows that violations and
    journeys still reference."""
    driver = get_by_id(db, driver_id)
    driver.status = "inactive"
    db.commit()


def get_driver_profile(
    db: Session,
    *,
    driver_id: int | None = None,
    driver_code: str | None = None,
    license_number: str | None = None,
) -> dict:
    from datetime import datetime, timedelta
    from app.services import violation_service

    driver: models.Driver | None = None
    if driver_id is not None:
        driver = get_by_id(db, driver_id)
    elif driver_code:
        driver = db.scalar(select(models.Driver).where(models.Driver.driver_code == driver_code.strip().upper()))
    elif license_number:
        driver = get_by_license(db, license_number)

    if driver is None:
        raise NotFoundError("Driver", driver_id or driver_code or license_number or "unknown")

    score, _, critical_flags, breakdown = violation_service.calculate_driver_score(db, driver.id)
    all_violations = list(
        db.scalars(
            select(models.Violation)
            .where(models.Violation.driver_id == driver.id)
            .order_by(models.Violation.occurred_at.desc())
        )
    )
    cutoff_12m = datetime.utcnow() - timedelta(days=365)
    violations_12m = [v for v in all_violations if v.occurred_at >= cutoff_12m]

    return {
        "driver_id": driver.id,
        "driver_code": driver.driver_code,
        "full_name": driver.full_name,
        "license_number": driver.license_number,
        "license_expiry": driver.license_expiry.isoformat(),
        "status": driver.status,
        "current_score": score,
        "total_km": driver.total_km,
        "critical_flags": critical_flags,
        "score_breakdown": breakdown,
        "past_12_months_violations_count": len(violations_12m),
        "past_12_months_violations": [
            {
                "id": v.id,
                "violation_type": v.violation_type,
                "severity": v.severity,
                "verification_status": v.verification_status,
                "occurred_at": v.occurred_at.isoformat(),
            }
            for v in violations_12m
        ],
        "total_archived_violations": len(all_violations),
    }
