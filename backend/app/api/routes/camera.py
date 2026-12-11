from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_manager
from app.db import models
from app.db.session import get_db
from app.schemas.camera import CameraConfigRead, CameraRunIn, CameraRunRead
from app.services import camera_service
from app.services.errors import NotFoundError, ValidationError_

router = APIRouter(prefix="/camera", tags=["camera"])


@router.get("/config", response_model=CameraConfigRead)
def camera_config(_user: models.User = Depends(get_current_user)):
    """Effective AI-camera thresholds (confidence gate, temporal window)."""
    return camera_service.get_camera_config()


@router.post("/runs", response_model=CameraRunRead)
def process_run(payload: CameraRunIn, db: Session = Depends(get_db),
                _manager: models.User = Depends(require_manager)):
    """Process one batch of frame detections from the (simulated) camera.

    Honesty: confident detections become PENDING violations (never
    auto-confirmed); low-confidence ones are logged as uncertain and raise
    nothing on their own.
    """
    try:
        return camera_service.process_camera_run(db, payload)
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))
