from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMBase

JOURNEY_STATUSES = ("scheduled", "pre_checks", "in_progress", "completed", "aborted")


class JourneyCreate(ORMBase):
    driver_id: int
    vehicle_id: int
    start_location: str = Field(default="", max_length=255)


class JourneyStart(ORMBase):
    start_location: str = Field(default="", max_length=255)


class JourneyEnd(ORMBase):
    end_location: str = Field(max_length=255)
    status: str = Field(default="completed", pattern="^(completed|aborted)$")


class JourneyRead(ORMBase):
    id: int
    driver_id: int
    vehicle_id: int
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    start_location: str
    end_location: str
    notes: str
    created_at: datetime
    updated_at: datetime


class JourneyEventRead(ORMBase):
    id: int
    journey_id: int
    event_type: str
    detail: str
    created_at: datetime
