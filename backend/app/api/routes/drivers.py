"""Driver REST routes.

Read access: any authenticated user. Mutations: fleet_manager and above.
Drivers can read/update only their own profile via /drivers/me.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.driver import DriverCreate, DriverRead, DriverUpdate
from app.services import driver_service
from app.services.errors import ConflictError, NotFoundError

router = APIRouter(prefix="/drivers", tags=["drivers"])


@router.get("", response_model=list[DriverRead])
def list_drivers(status_filter: str | None = None, db: Session = Depends(get_db),
                 _user: models.User = Depends(get_current_user)):
    return driver_service.list_drivers(db, status=status_filter)


@router.get("/me", response_model=DriverRead)
def my_profile(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.driver_id is None:
        raise HTTPException(status_code=404, detail="This account is not linked to a driver profile")
    try:
        return driver_service.get_by_id(db, current_user.driver_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("", response_model=DriverRead, status_code=status.HTTP_201_CREATED)
def create_driver(payload: DriverCreate, db: Session = Depends(get_db),
                  _manager: models.User = Depends(require_manager)):
    try:
        return driver_service.create_driver(db, payload)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.message)


@router.get("/lookup")
def lookup_driver_profile(
    driver_id: int | None = None,
    driver_code: str | None = None,
    license_number: str | None = None,
    db: Session = Depends(get_db),
    _user: models.User = Depends(get_current_user),
):
    try:
        return driver_service.get_driver_profile(
            db,
            driver_id=driver_id,
            driver_code=driver_code,
            license_number=license_number,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{driver_id}", response_model=DriverRead)
def get_driver(driver_id: int, db: Session = Depends(get_db),
               _user: models.User = Depends(get_current_user)):
    try:
        return driver_service.get_by_id(db, driver_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/{driver_id}", response_model=DriverRead)
def update_driver(driver_id: int, payload: DriverUpdate, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    # A driver-role account may only edit its own profile.
    if current_user.role == "driver" and current_user.driver_id != driver_id:
        raise HTTPException(status_code=403, detail="Drivers can only update their own profile")
    try:
        return driver_service.update_driver(db, driver_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_driver(driver_id: int, db: Session = Depends(get_db),
                      _manager: models.User = Depends(require_manager)):
    try:
        driver_service.delete_driver(db, driver_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
