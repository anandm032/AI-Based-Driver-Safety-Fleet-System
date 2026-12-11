"""Journey tracking: live GPS ingestion with honest speed handling.

Rules enforced here (not in the router) so any future entry point gets the
same guarantees:
- Points can only be added to a journey that exists; only in_progress or
  completed journeys accept points (a scheduled journey has no device moving).
- A fix without speed data stores speed_kmh=None - absence of speed is NOT
  zero speed and never silently treated as safe.
- Overspeed detection requires a speed limit supplied by the caller; without
  a limit the classification is 'no_limit_available', never 'within_limit'.
- Auto-violations are only recorded when a reliable limit exists AND the fix
  carried speed data. Uncertain situations never raise violations.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import models
from app.schemas.sensor import GpsReadingCreate
from app.services import gps_service, violation_service
from app.services.errors import NotFoundError, ValidationError_


def classify_speed(speed_kmh: float | None, speed_limit_kmh: float | None) -> str:
    """Single source of truth for the overspeed rule - imported from the GPS
    service so manual and automatic entry points cannot drift."""
    return gps_service.classify_speed(speed_kmh, speed_limit_kmh)


def get_journey_or_404(db: Session, journey_id: int) -> models.Journey:
    journey = db.get(models.Journey, journey_id)
    if journey is None:
        raise NotFoundError("Journey", journey_id)
    return journey


def ingest_point(db: Session, payload: GpsReadingCreate) -> models.GpsReading:
    """Record one GPS fix on a journey, applying the honesty rules."""
    journey = get_journey_or_404(db, payload.journey_id)
    if journey.status not in ("in_progress", "completed"):
        raise ValidationError_(
            f"Journey #{journey.id} is '{journey.status}'; GPS points can only be "
            "recorded once the journey has started"
        )

    if payload.speed_kmh is not None and payload.speed_kmh > 300.0:
        raise ValidationError_("speed_kmh above 300 is not plausible for a road vehicle")

    reading = models.GpsReading(
        journey_id=payload.journey_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        satellites=payload.satellites,
        is_simulation=payload.is_simulation,
    )
    db.add(reading)

    overspeed = classify_speed(payload.speed_kmh, payload.speed_limit_kmh)
    if overspeed == "over_limit":
        # Only a fix WITH speed data and an explicit limit can raise a
        # violation; the limit used is recorded so evaluators can audit it.
        violation_service.record_violation(
            db,
            ViolationCreateForJourney(journey, payload),
            occurred_at=datetime.utcnow(),
        )
        db.add(
            models.JourneyEvent(
                journey_id=journey.id,
                event_type="overspeed_detected",
                detail=(
                    f"{payload.speed_kmh:.0f} km/h against an explicit limit of "
                    f"{payload.speed_limit_kmh:.0f} km/h (source: caller-supplied)"
                ),
            )
        )
    db.commit()
    db.refresh(reading)
    return reading


def ViolationCreateForJourney(journey: models.Journey, payload: GpsReadingCreate):
    from app.schemas.violation import ViolationCreate

    return ViolationCreate(
        driver_id=journey.driver_id,
        vehicle_id=journey.vehicle_id,
        journey_id=journey.id,
        violation_type="overspeed",
        severity="major",
        confidence=1.0,
        source="gps",
        description=(
            f"GPS-reported {payload.speed_kmh:.0f} km/h exceeded the explicitly "
            f"supplied limit of {payload.speed_limit_kmh:.0f} km/h"
        ),
    )


def journey_track_enriched(db: Session, journey_id: int) -> dict:
    """Track + per-point speed classification (no invented limits)."""
    journey = get_journey_or_404(db, journey_id)
    readings = gps_service.journey_track(db, journey_id)
    settings = get_settings()
    limit = settings.default_speed_limit_kmh
    points = []
    for r in readings:
        classification = gps_service.classify_speed(r.speed_kmh, limit)
        points.append(
            {
                "id": r.id,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "speed_kmh": r.speed_kmh,
                "satellites": r.satellites,
                "is_simulation": r.is_simulation,
                "recorded_at": r.recorded_at,
                "classification": classification,
            }
        )
    stats = gps_service.journey_speed_stats(db, journey_id)
    stats["speed_limit_kmh"] = limit
    return {
        "journey_id": journey.id,
        "journey_status": journey.status,
        "driver_id": journey.driver_id,
        "vehicle_id": journey.vehicle_id,
        "speed_limit_kmh": limit,
        "speed_limit_source": (
            "config:default_speed_limit_kmh" if limit is not None else "none"
        ),
        "stats": stats,
        "points": points,
    }
