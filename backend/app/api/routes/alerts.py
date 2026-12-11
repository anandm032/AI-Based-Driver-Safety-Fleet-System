"""Vehicle owner alert endpoints."""

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.services import alert_service
from app.services.errors import NotFoundError

router = APIRouter(prefix="/alerts", tags=["alerts"])


class OwnerAlertRead(BaseModel):
    id: int
    driver_id: int
    vehicle_id: int
    journey_id: int | None
    alert_type: str
    severity: str
    message: str
    acknowledged: bool
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("", response_model=list[OwnerAlertRead])
def list_alerts(
    driver_id: int | None = None,
    vehicle_id: int | None = None,
    journey_id: int | None = None,
    unacknowledged_only: bool = False,
    db: Session = Depends(get_db),
    _user: models.User = Depends(get_current_user),
):
    return alert_service.list_owner_alerts(
        db,
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        journey_id=journey_id,
        unacknowledged_only=unacknowledged_only,
    )


@router.post("/{alert_id}/acknowledge", response_model=OwnerAlertRead)
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    _manager: models.User = Depends(require_manager),
):
    try:
        return alert_service.acknowledge_alert(db, alert_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
