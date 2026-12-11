from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMBase

SCREENING_RESULTS = ("pass", "failed", "inconclusive", "not_completed")


class ScreeningCreate(ORMBase):
    driver_id: int
    journey_id: int | None = None
    device_id: str = Field(default="simulated-esp32", max_length=50)
    is_simulation: bool = True


class ScreeningResult(ORMBase):
    """Submit the outcome of a screening session. raw_reading is a prototype
    MQ-3 vapour value in arbitrary units - NEVER a BAC."""

    raw_reading: float | None = Field(default=None, ge=0.0)
    result: str
    warmup_ok: bool = False
    calibrated: bool = False
    sample_count: int = Field(default=0, ge=0)
    notes: str = Field(default="", max_length=2000)

    from pydantic import field_validator

    @field_validator("result")
    @classmethod
    def valid_result(cls, v: str) -> str:
        if v not in SCREENING_RESULTS:
            raise ValueError(f"result must be one of {SCREENING_RESULTS}")
        return v


class ScreeningRead(ORMBase):
    id: int
    driver_id: int
    journey_id: int | None
    device_id: str
    is_simulation: bool
    raw_reading: float | None
    result: str
    warmup_ok: bool
    calibrated: bool
    sample_count: int
    notes: str
    created_at: datetime


class GpsReadingCreate(ORMBase):
    journey_id: int
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    speed_kmh: float | None = Field(default=None, ge=0.0)
    satellites: int | None = Field(default=None, ge=0)
    is_simulation: bool = True
    # Caller-supplied limit for THIS reading. Without it, overspeed can never
    # be classified and no automatic violation can be raised.
    speed_limit_kmh: float | None = Field(default=None, ge=0.0)


class GpsReadingRead(ORMBase):
    id: int
    journey_id: int
    latitude: float
    longitude: float
    speed_kmh: float | None
    satellites: int | None
    is_simulation: bool
    recorded_at: datetime


class SensorEventCreate(ORMBase):
    device_id: str = Field(max_length=50)
    sensor_type: str
    event_type: str
    is_simulation: bool = True
    detail: str = Field(default="", max_length=2000)


class SensorEventRead(ORMBase):
    id: int
    device_id: str
    sensor_type: str
    event_type: str
    is_simulation: bool
    detail: str
    created_at: datetime
