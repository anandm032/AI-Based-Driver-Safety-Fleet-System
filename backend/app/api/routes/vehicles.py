from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.assignment import AssignmentCreate, AssignmentEnd, AssignmentRead
from app.schemas.vehicle import VehicleCreate, VehicleRead, VehicleUpdate
from app.services import vehicle_service
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


@router.get("", response_model=list[VehicleRead])
def list_vehicles(status_filter: str | None = None, db: Session = Depends(get_db),
                 _user: models.User = Depends(get_current_user)):
    return vehicle_service.list_vehicles(db, status=status_filter)


@router.post("", response_model=VehicleRead, status_code=status.HTTP_201_CREATED)
def create_vehicle(payload: VehicleCreate, db: Session = Depends(get_db),
                   _manager: models.User = Depends(require_manager)):
    try:
        return vehicle_service.create_vehicle(db, payload)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.message)


# ---- Assignments (declared before /{vehicle_id} so literal paths match first) ----
@router.post("/assignments", response_model=AssignmentRead, status_code=status.HTTP_201_CREATED)
def assign_driver(payload: AssignmentCreate, db: Session = Depends(get_db),
                  _manager: models.User = Depends(require_manager)):
    try:
        return vehicle_service.assign_driver(db, payload)
    except (NotFoundError, ConflictError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 409 if isinstance(exc, ConflictError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/assignments/{assignment_id}/end", response_model=AssignmentRead)
def end_assignment(assignment_id: int, payload: AssignmentEnd, db: Session = Depends(get_db),
                   _manager: models.User = Depends(require_manager)):
    try:
        return vehicle_service.end_assignment(db, assignment_id, payload)
    except (NotFoundError, InvalidTransitionError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/assignments", response_model=list[AssignmentRead])
def list_assignments(vehicle_id: int | None = None, driver_id: int | None = None,
                     active_only: bool = False, db: Session = Depends(get_db),
                     _user: models.User = Depends(get_current_user)):
    return vehicle_service.list_assignments(db, vehicle_id=vehicle_id, driver_id=driver_id, active_only=active_only)


@router.get("/assignments/history")
def assignment_history(vehicle_id: int | None = None, driver_id: int | None = None,
                       db: Session = Depends(get_db),
                       _user: models.User = Depends(get_current_user)):
    """Open + closed assignments with driver/vehicle display names, newest first."""
    return vehicle_service.assignment_history(db, vehicle_id=vehicle_id, driver_id=driver_id)


@router.get("/{vehicle_id}", response_model=VehicleRead)
def get_vehicle(vehicle_id: int, db: Session = Depends(get_db),
                _user: models.User = Depends(get_current_user)):
    try:
        return vehicle_service.get_by_id(db, vehicle_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/{vehicle_id}", response_model=VehicleRead)
def update_vehicle(vehicle_id: int, payload: VehicleUpdate, db: Session = Depends(get_db),
                   _manager: models.User = Depends(require_manager)):
    try:
        return vehicle_service.update_vehicle(db, vehicle_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
