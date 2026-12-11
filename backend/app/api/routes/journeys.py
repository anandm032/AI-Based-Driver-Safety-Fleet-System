from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.journey import JourneyCreate, JourneyEnd, JourneyEventRead, JourneyRead, JourneyStart
from app.services import journey_service
from app.services.errors import InvalidTransitionError, NotFoundError, ValidationError_

router = APIRouter(prefix="/journeys", tags=["journeys"])


@router.get("", response_model=list[JourneyRead])
def list_journeys(driver_id: int | None = None, vehicle_id: int | None = None,
                  status_filter: str | None = None, db: Session = Depends(get_db),
                  _user: models.User = Depends(get_current_user)):
    return journey_service.list_journeys(db, driver_id=driver_id, vehicle_id=vehicle_id, status=status_filter)


@router.post("", response_model=JourneyRead, status_code=status.HTTP_201_CREATED)
def create_journey(payload: JourneyCreate, db: Session = Depends(get_db),
                   _manager: models.User = Depends(require_manager)):
    try:
        return journey_service.create_journey(db, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/history")
def journey_history(driver_id: int | None = None, vehicle_id: int | None = None,
                    status_filter: str | None = None, db: Session = Depends(get_db),
                    _user: models.User = Depends(get_current_user)):
    """Open + completed journeys enriched with names and latest screening."""
    return journey_service.journey_history(db, driver_id=driver_id, vehicle_id=vehicle_id,
                                           status=status_filter)


@router.post("/check-periodic-alcohol")
def check_periodic_alcohol(
    db: Session = Depends(get_db),
    _manager: models.User = Depends(require_manager),
):
    created = journey_service.check_periodic_alcohol_timers(db)
    return {"alerts_created": len(created), "alert_ids": [a.id for a in created]}


@router.get("/{journey_id}", response_model=JourneyRead)
def get_journey(journey_id: int, db: Session = Depends(get_db),
                _user: models.User = Depends(get_current_user)):
    try:
        return journey_service.get_by_id(db, journey_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/{journey_id}/pre-checks", response_model=JourneyRead)
def start_pre_checks(journey_id: int, db: Session = Depends(get_db),
                      _manager: models.User = Depends(require_manager)):
    try:
        return journey_service.start_pre_checks(db, journey_id)
    except (NotFoundError, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/{journey_id}/start", response_model=JourneyRead)
def start_journey(journey_id: int, payload: JourneyStart, db: Session = Depends(get_db),
                  _manager: models.User = Depends(require_manager)):
    try:
        return journey_service.start_journey(db, journey_id, payload)
    except (NotFoundError, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/{journey_id}/end", response_model=JourneyRead)
def end_journey(journey_id: int, payload: JourneyEnd, db: Session = Depends(get_db),
                _manager: models.User = Depends(require_manager)):
    try:
        return journey_service.end_journey(db, journey_id, payload)
    except (NotFoundError, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/{journey_id}/events", response_model=list[JourneyEventRead])
def list_events(journey_id: int, db: Session = Depends(get_db),
                _user: models.User = Depends(get_current_user)):
    try:
        return journey_service.list_events(db, journey_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
