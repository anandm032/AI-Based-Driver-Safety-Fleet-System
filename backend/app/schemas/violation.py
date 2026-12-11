from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMBase

VIOLATION_TYPES = (
    "phone_usage",
    "drowsiness",
    "distraction",
    "smoking",
    "seatbelt",
    "overspeed",
)
SEVERITIES = ("minor", "major", "critical")
VERIFICATION_STATUSES = ("pending", "verified", "rejected", "uncertain")


class ViolationCreate(ORMBase):
    driver_id: int
    vehicle_id: int
    journey_id: int | None = None
    violation_type: str
    severity: str = Field(default="minor")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source: str = Field(default="system", pattern="^(camera|gps|sensor|manual|system)$")
    description: str = Field(default="", max_length=2000)

    from pydantic import field_validator

    @field_validator("violation_type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        if v not in VIOLATION_TYPES:
            raise ValueError(f"violation_type must be one of {VIOLATION_TYPES}")
        return v

    @field_validator("severity")
    @classmethod
    def valid_severity(cls, v: str) -> str:
        if v not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}")
        return v


class ViolationUpdate(ORMBase):
    verification_status: str | None = None
    description: str | None = Field(default=None, max_length=2000)


class ViolationRead(ORMBase):
    id: int
    driver_id: int
    vehicle_id: int
    journey_id: int | None
    violation_type: str
    severity: str
    confidence: float
    verification_status: str
    source: str
    description: str
    occurred_at: datetime
    created_at: datetime
