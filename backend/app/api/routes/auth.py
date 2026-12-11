"""Authentication and user management routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth_deps import get_current_user, require_admin
from app.db import models
from app.db.session import get_db
from app.schemas.user import LoginRequest, PasswordChange, TokenResponse, UserCreate, UserRead
from app.services import user_service
from app.services.errors import ConflictError, NotFoundError, ValidationError_

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    try:
        user, token = user_service.authenticate(db, payload.username, payload.password)
    except ValidationError_ as exc:
        raise HTTPException(status_code=401, detail=exc.message)
    return TokenResponse(
        access_token=token,
        user=UserRead.model_validate(user, from_attributes=True),
    )


@router.get("/auth/me", response_model=UserRead)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.post("/auth/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange,
                    current_user: models.User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    from app.core.security import hash_password, verify_password

    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=422, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db),
                _admin: models.User = Depends(require_admin)):
    try:
        return user_service.create_user(db, payload.username, payload.email, payload.password,
                                        payload.role, payload.driver_id)
    except (ConflictError, ValidationError_, NotFoundError) as exc:
        code = 409 if isinstance(exc, ConflictError) else 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=exc.message)


@router.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db), _admin: models.User = Depends(require_admin)):
    return user_service.list_users(db)
