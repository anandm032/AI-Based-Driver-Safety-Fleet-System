"""GPS reading ingestion and journey tracking queries.

Speed handling is honest by design: a reading without speed data stores
speed_kmh=None, and overspeed classification requires a caller-supplied
speed limit - the system never invents one.
"""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.sensor import GpsReadingCreate
from app.services.errors import NotFoundError


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_journey_distance_km(db: Session, journey_id: int) -> float:
    readings = journey_track(db, journey_id)
    if len(readings) < 2:
        return 0.0
    total = 0.0
    for prev, curr in zip(readings, readings[1:]):
        total += _haversine_km(prev.latitude, prev.longitude, curr.latitude, curr.longitude)
    return round(total, 3)


def record_gps_point(db: Session, payload: GpsReadingCreate) -> models.GpsReading:
    journey = db.get(models.Journey, payload.journey_id)
    if journey is None:
        raise NotFoundError("Journey", payload.journey_id)

    reading = models.GpsReading(
        journey_id=payload.journey_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        satellites=payload.satellites,
        is_simulation=payload.is_simulation,
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return reading


def journey_track(db: Session, journey_id: int) -> list[models.GpsReading]:
    journey = db.get(models.Journey, journey_id)
    if journey is None:
        raise NotFoundError("Journey", journey_id)
    return list(
        db.scalars(
            select(models.GpsReading)
            .where(models.GpsReading.journey_id == journey_id)
            .order_by(models.GpsReading.recorded_at, models.GpsReading.id)
        )
    )


def journey_speed_stats(db: Session, journey_id: int) -> dict:
    """Summary of recorded speeds. Returns None-valued stats when the fix
    never carried speed data - absence of speed data is NOT zero speed."""
    readings = journey_track(db, journey_id)
    speeds = [r.speed_kmh for r in readings if r.speed_kmh is not None]
    return {
        "points": len(readings),
        "points_with_speed": len(speeds),
        "max_speed_kmh": max(speeds) if speeds else None,
        "avg_speed_kmh": (sum(speeds) / len(speeds)) if speeds else None,
        "speed_limit_kmh": None,
    }


def classify_speed(speed_kmh: float | None, speed_limit_kmh: float | None) -> str:
    """Only compare against a limit the caller explicitly provided."""
    if speed_kmh is None:
        return "unknown"
    if speed_limit_kmh is None:
        return "no_limit_available"
    return "over_limit" if speed_kmh > speed_limit_kmh else "within_limit"
