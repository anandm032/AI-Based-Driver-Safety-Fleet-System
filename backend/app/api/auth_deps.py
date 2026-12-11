"""FastAPI authentication dependencies.

Usage in a route:
    @router.post("", dependencies=[Depends(require_manager)])
    def ...(..., current_user: models.User = Depends(get_current_user)):
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenError, decode_token
from app.db import models
from app.db.session import get_db
from app.services import user_service
from app.services.errors import NotFoundError

bearer_scheme = HTTPBearer(auto_error=True)


def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    try:
        return decode_token(credentials.credentials)
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))


def get_current_user(payload: dict = Depends(get_token_payload), db: Session = Depends(get_db)) -> models.User:
    try:
        return user_service.get_user_by_id(db, int(payload["sub"]))
    except (ValueError, NotFoundError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown user")


def require_role(minimum_role: str):
    def dependency(current_user: models.User = Depends(get_current_user)) -> models.User:
        if user_service.ROLE_RANK.get(current_user.role, -1) < user_service.ROLE_RANK[minimum_role]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return current_user

    return dependency


def require_manager(current_user: models.User = Depends(require_role("fleet_manager"))) -> models.User:
    return current_user


def require_admin(current_user: models.User = Depends(require_role("admin"))) -> models.User:
    return current_user
