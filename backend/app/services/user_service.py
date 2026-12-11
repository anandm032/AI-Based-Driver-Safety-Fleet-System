"""User account and authentication service.

Roles: admin > fleet_manager > driver. Admins manage accounts; drivers can
only access their own profile.
"""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db import models
from app.services.errors import ConflictError, NotFoundError, ValidationError_

logger = logging.getLogger(__name__)

VALID_ROLES = ("admin", "fleet_manager", "driver")
ROLE_RANK = {"admin": 2, "fleet_manager": 1, "driver": 0}


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
def get_user_by_username(db: Session, username: str) -> models.User | None:
    return db.scalar(select(models.User).where(models.User.username == username.strip().lower()))


def get_user_by_id(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise NotFoundError("User", user_id)
    return user


def list_users(db: Session) -> list[models.User]:
    return list(db.scalars(select(models.User).order_by(models.User.id)))


def create_user(db: Session, username: str, email: str, password: str, role: str,
                driver_id: int | None = None) -> models.User:
    if role not in VALID_ROLES:
        raise ValidationError_(f"role must be one of {VALID_ROLES}")
    if len(password) < 8:
        raise ValidationError_("Password must be at least 8 characters")
    if get_user_by_username(db, username) is not None:
        raise ConflictError(f"Username '{username}' is already taken")

    email_norm = email.strip().lower()
    if db.scalar(select(models.User).where(models.User.email == email_norm)) is not None:
        raise ConflictError(f"Email '{email_norm}' is already registered")

    if role == "driver":
        if driver_id is None:
            raise ValidationError_("A driver account must be linked to a driver profile (driver_id)")
        if db.get(models.Driver, driver_id) is None:
            raise NotFoundError("Driver", driver_id)
        if db.scalar(select(models.User).where(models.User.driver_id == driver_id)) is not None:
            raise ConflictError("This driver profile already has a user account")

    user = models.User(
        username=username.strip().lower(),
        email=email_norm,
        password_hash=hash_password(password),
        role=role,
        driver_id=driver_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("User created: %s (role=%s)", user.username, user.role)
    return user


def authenticate(db: Session, username: str, password: str) -> tuple[models.User, str]:
    """Returns (user, token). Raises ValidationError_ on bad credentials."""
    user = get_user_by_username(db, username)
    if user is None or not verify_password(password, user.password_hash):
        logger.warning("Failed login attempt for username=%r", username)
        raise ValidationError_("Incorrect username or password")
    if not user.is_active:
        raise ValidationError_("This account has been deactivated")
    token = create_access_token(subject=str(user.id), role=user.role)
    return user, token


# --------------------------------------------------------------------------
# Role-based access helpers (used as FastAPI dependencies)
# --------------------------------------------------------------------------
def require_role(minimum_role: str):
    def checker(payload: dict) -> None:
        if ROLE_RANK.get(payload.get("role"), -1) < ROLE_RANK[minimum_role]:
            raise ValidationError_("Insufficient role for this operation")

    return checker
