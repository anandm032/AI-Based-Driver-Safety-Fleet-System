from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas.common import ORMBase


class VehicleBase(ORMBase):
    registration_number: str = Field(min_length=4, max_length=20)
    make: str = Field(min_length=2, max_length=50)
    model: str = Field(min_length=1, max_length=50)
    model_year: int = Field(ge=1980, le=2100)
    status: str = Field(default="available", pattern="^(available|in_use|maintenance)$")

    @field_validator("registration_number", "make", "model")
    @classmethod
    def strip_values(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("value cannot be blank")
        return v.upper() if cls is VehicleBase and v == v else v


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(ORMBase):
    make: str | None = Field(default=None, min_length=2, max_length=50)
    model: str | None = Field(default=None, min_length=1, max_length=50)
    model_year: int | None = Field(default=None, ge=1980, le=2100)
    status: str | None = Field(default=None, pattern="^(available|in_use|maintenance)$")


class VehicleRead(VehicleBase):
    id: int
    vehicle_code: str
    created_at: datetime
    updated_at: datetime
