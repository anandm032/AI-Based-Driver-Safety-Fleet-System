"""Alcohol screening sessions (pre-journey).

Honesty contract enforced here:
- raw_reading is a prototype MQ-3 alcohol-VAPOUR value in arbitrary ADC
  units. Nothing in this module computes or implies a BAC.
- A screening whose samples are missing, device not warmed up or not
  calibrated can only end as 'inconclusive' or 'not_completed' - never 'pass'.
- Journey approval rule: a journey may only leave 'pre_checks' when a
  completed screening for that journey has result 'pass'.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.sensor import ScreeningCreate, ScreeningResult
from app.services.errors import InvalidTransitionError, NotFoundError, ValidationError_


def get_by_id(db: Session, screening_id: int) -> models.AlcoholScreening:
    screening = db.get(models.AlcoholScreening, screening_id)
    if screening is None:
        raise NotFoundError("AlcoholScreening", screening_id)
    return screening


def list_screenings(db: Session, driver_id: int | None = None,
                    journey_id: int | None = None) -> list[models.AlcoholScreening]:
    stmt = select(models.AlcoholScreening).order_by(models.AlcoholScreening.id.desc())
    if driver_id is not None:
        stmt = stmt.where(models.AlcoholScreening.driver_id == driver_id)
    if journey_id is not None:
        stmt = stmt.where(models.AlcoholScreening.journey_id == journey_id)
    return list(db.scalars(stmt))


def create_screening(db: Session, payload: ScreeningCreate) -> models.AlcoholScreening:
    driver = db.get(models.Driver, payload.driver_id)
    if driver is None:
        raise NotFoundError("Driver", payload.driver_id)
    if payload.journey_id is not None:
        journey = db.get(models.Journey, payload.journey_id)
        if journey is None:
            raise NotFoundError("Journey", payload.journey_id)
        if journey.driver_id != payload.driver_id:
            raise ValidationError_("Screening driver does not match the journey driver")

    screening = models.AlcoholScreening(
        driver_id=payload.driver_id,
        journey_id=payload.journey_id,
        device_id=payload.device_id,
        is_simulation=payload.is_simulation,
    )
    db.add(screening)
    db.commit()
    db.refresh(screening)
    return screening


def submit_result(db: Session, screening_id: int, payload: ScreeningResult) -> models.AlcoholScreening:
    screening = get_by_id(db, screening_id)
    if screening.result not in ("not_completed",):
        raise InvalidTransitionError("Screening already has a submitted result")

    result = payload.result
    # Guard rails: without a valid sample on a warmed-up, calibrated device,
    # only non-pass outcomes are honest.
    if result == "pass":
        if payload.raw_reading is None:
            raise ValidationError_("A pass result requires a raw sensor reading")
        if payload.sample_count <= 0:
            raise ValidationError_("A pass result requires at least one validated sample")
        if not payload.warmup_ok or not payload.calibrated:
            raise ValidationError_("A pass result requires warm-up and calibration to be OK")

    if payload.raw_reading is None and result in ("pass", "failed"):
        raise ValidationError_(f"result '{result}' cannot be recorded without a sensor reading; use 'inconclusive'")

    screening.raw_reading = payload.raw_reading
    screening.result = result
    screening.warmup_ok = payload.warmup_ok
    screening.calibrated = payload.calibrated
    screening.sample_count = payload.sample_count
    screening.notes = payload.notes
    db.commit()
    db.refresh(screening)
    return screening


def journey_screening_allows_start(db: Session, journey_id: int) -> tuple[bool, str]:
    """Approval rule used by the journey service before 'pre_checks' ->
    'in_progress'. Returns (allowed, reason)."""
    screening = db.scalar(
        select(models.AlcoholScreening)
        .where(models.AlcoholScreening.journey_id == journey_id)
        .order_by(models.AlcoholScreening.id.desc())
        .limit(1)
    )
    if screening is None:
        return False, "No alcohol screening recorded for this journey"
    if screening.result != "pass":
        return False, f"Screening result is '{screening.result}'; a 'pass' is required"
    return True, "Screening passed"
