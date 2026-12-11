from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.violation import ViolationCreate, ViolationRead, ViolationUpdate
from app.services import violation_service
from app.services.errors import NotFoundError, ValidationError_

router = APIRouter(prefix="/violations", tags=["violations"])


@router.get("", response_model=list[ViolationRead])
def list_violations(driver_id: int | None = None, vehicle_id: int | None = None,
                    journey_id: int | None = None, verification_status: str | None = None,
                    violation_type: str | None = None, db: Session = Depends(get_db),
                    _user: models.User = Depends(get_current_user)):
    return violation_service.list_violations(
        db, driver_id=driver_id, vehicle_id=vehicle_id, journey_id=journey_id,
        verification_status=verification_status, violation_type=violation_type,
    )


@router.post("", response_model=ViolationRead, status_code=status.HTTP_201_CREATED)
def record_violation(payload: ViolationCreate, db: Session = Depends(get_db),
                     _manager: models.User = Depends(require_manager)):
    try:
        return violation_service.record_violation(db, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/{violation_id}", response_model=ViolationRead)
def get_violation(violation_id: int, db: Session = Depends(get_db),
                  _user: models.User = Depends(get_current_user)):
    try:
        return violation_service.get_by_id(db, violation_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/{violation_id}", response_model=ViolationRead)
def update_violation(violation_id: int, payload: ViolationUpdate, db: Session = Depends(get_db),
                     _manager: models.User = Depends(require_manager)):
    try:
        return violation_service.update_verification(db, violation_id, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))
