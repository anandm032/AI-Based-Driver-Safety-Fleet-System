from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBase

USERNAME_RE = r"^[a-z0-9_.-]{3,50}$"


class UserCreate(ORMBase):
    username: str = Field(pattern=USERNAME_RE)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern="^(admin|fleet_manager|driver)$")
    driver_id: int | None = None

    @field_validator("email")
    @classmethod
    def email_format(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("invalid email address")
        return v


class UserRead(ORMBase):
    id: int
    username: str
    email: str
    role: str
    driver_id: int | None
    is_active: bool
    created_at: datetime


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
