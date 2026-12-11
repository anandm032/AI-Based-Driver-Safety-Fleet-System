"""Vehicle owner alert creation and listing."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.services.errors import NotFoundError


def create_owner_alert(
    db: Session,
    *,
    driver_id: int,
    vehicle_id: int,
    alert_type: str,
    message: str,
    journey_id: int | None = None,
    severity: str = "high",
) -> models.OwnerAlert:
    alert = models.OwnerAlert(
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        journey_id=journey_id,
        alert_type=alert_type,
        severity=severity,
        message=message,
    )
    db.add(alert)
    db.flush()
    return alert


def list_owner_alerts(
    db: Session,
    *,
    driver_id: int | None = None,
    vehicle_id: int | None = None,
    journey_id: int | None = None,
    unacknowledged_only: bool = False,
) -> list[models.OwnerAlert]:
    stmt = select(models.OwnerAlert).order_by(models.OwnerAlert.created_at.desc(), models.OwnerAlert.id.desc())
    if driver_id is not None:
        stmt = stmt.where(models.OwnerAlert.driver_id == driver_id)
    if vehicle_id is not None:
        stmt = stmt.where(models.OwnerAlert.vehicle_id == vehicle_id)
    if journey_id is not None:
        stmt = stmt.where(models.OwnerAlert.journey_id == journey_id)
    if unacknowledged_only:
        stmt = stmt.where(models.OwnerAlert.acknowledged.is_(False))
    return list(db.scalars(stmt))


def acknowledge_alert(db: Session, alert_id: int) -> models.OwnerAlert:
    alert = db.get(models.OwnerAlert, alert_id)
    if alert is None:
        raise NotFoundError("OwnerAlert", alert_id)
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return alert
