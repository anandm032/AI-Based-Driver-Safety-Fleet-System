from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.sensor import (
    GpsReadingCreate,
    GpsReadingRead,
    ScreeningCreate,
    ScreeningRead,
    ScreeningResult,
    SensorEventRead,
)
from app.services import gps_service, screening_device_service, screening_service, tracking_service
from app.services.errors import InvalidTransitionError, NotFoundError, ValidationError_

from sqlalchemy import select

router = APIRouter(prefix="/sensors", tags=["sensors"])


# ---- Alcohol screening (prototype MQ-3 vapour screening, NOT BAC) ----
@router.post("/alcohol-screenings", response_model=ScreeningRead, status_code=status.HTTP_201_CREATED)
def create_screening(payload: ScreeningCreate, db: Session = Depends(get_db),
                     _manager: models.User = Depends(require_manager)):
    try:
        return screening_service.create_screening(db, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/alcohol-screenings/{screening_id}/result", response_model=ScreeningRead)
def submit_screening_result(screening_id: int, payload: ScreeningResult, db: Session = Depends(get_db),
                            _manager: models.User = Depends(require_manager)):
    try:
        return screening_service.submit_result(db, screening_id, payload)
    except (NotFoundError, InvalidTransitionError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/alcohol-screenings", response_model=list[ScreeningRead])
def list_screenings(driver_id: int | None = None, journey_id: int | None = None,
                    db: Session = Depends(get_db), _user: models.User = Depends(get_current_user)):
    return screening_service.list_screenings(db, driver_id=driver_id, journey_id=journey_id)


@router.get("/screening-config")
def get_screening_config(_user: models.User = Depends(get_current_user)):
    """Effective MQ-3 screening configuration (thresholds, warm-up, samples)."""
    return screening_device_service.get_screening_config()


@router.post("/alcohol-screenings/{screening_id}/evaluate", response_model=ScreeningRead)
def evaluate_screening(screening_id: int, db: Session = Depends(get_db),
                       _manager: models.User = Depends(require_manager)):
    """Collect real protocol samples from the (simulated) device and evaluate.

    The simulator path streams genuine protocol frames; with hardware, the
    same loop runs over USB serial. Results stay screening statuses - never BAC.
    """
    try:
        return screening_device_service.collect_and_evaluate(db, screening_id)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/sensor-events", response_model=list[SensorEventRead])
def list_sensor_events(sensor_type: str | None = None, db: Session = Depends(get_db),
                       _user: models.User = Depends(get_current_user)):
    """Hardware health log (connections, warm-ups, failures) - honest record
    of what actually happened, including simulation runs."""
    stmt = select(models.SensorEvent).order_by(models.SensorEvent.id.desc()).limit(100)
    if sensor_type:
        stmt = stmt.where(models.SensorEvent.sensor_type == sensor_type)
    return list(db.scalars(stmt))


# ---- GPS ----
@router.post("/gps-readings", response_model=GpsReadingRead, status_code=status.HTTP_201_CREATED)
def record_gps(payload: GpsReadingCreate, db: Session = Depends(get_db),
               _manager: models.User = Depends(require_manager)):
    try:
        return gps_service.record_gps_point(db, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/journeys/{journey_id}/track", response_model=list[GpsReadingRead])
def journey_track(journey_id: int, db: Session = Depends(get_db),
                  _user: models.User = Depends(get_current_user)):
    try:
        return gps_service.journey_track(db, journey_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/journeys/{journey_id}/speed-stats")
def journey_speed_stats(journey_id: int, db: Session = Depends(get_db),
                        _user: models.User = Depends(get_current_user)):
    try:
        return gps_service.journey_speed_stats(db, journey_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---- Journey tracking (Phase 8) ----
@router.post("/journeys/{journey_id}/track", response_model=GpsReadingRead, status_code=status.HTTP_201_CREATED)
def ingest_track_point(journey_id: int, payload: GpsReadingCreate,
                       db: Session = Depends(get_db),
                       _manager: models.User = Depends(require_manager)):
    """Ingest one GPS fix with honest speed handling: no speed data stores
    NULL, and an overspeed violation requires an explicitly supplied limit."""
    payload.journey_id = journey_id
    try:
        return tracking_service.ingest_point(db, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/journeys/{journey_id}/track/enriched")
def enriched_track(journey_id: int, db: Session = Depends(get_db),
                   _user: models.User = Depends(get_current_user)):
    """Track + per-point speed classification + honest stats (NULL speed
    counts stay separate; classification reflects the configured limit)."""
    try:
        return tracking_service.journey_track_enriched(db, journey_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
