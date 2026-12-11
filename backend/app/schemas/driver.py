from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas.common import ORMBase


class DriverBase(ORMBase):
    full_name: str = Field(min_length=2, max_length=120)
    license_number: str = Field(min_length=4, max_length=50)
    license_expiry: date
    phone: str = Field(min_length=7, max_length=20)
    status: str = Field(default="active", pattern="^(active|inactive|suspended)$")

    @field_validator("full_name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("full_name cannot be blank")
        return v.strip()


class DriverCreate(DriverBase):
    pass


class DriverUpdate(ORMBase):
    """Partial update: only provided fields are applied."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    license_expiry: date | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    status: str | None = Field(default=None, pattern="^(active|inactive|suspended)$")


class DriverRead(DriverBase):
    id: int
    driver_code: str
    created_at: datetime
    updated_at: datetime
