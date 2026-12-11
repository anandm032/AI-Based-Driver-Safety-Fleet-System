from datetime import date, datetime

from pydantic import Field, model_validator

from app.schemas.common import ORMBase


class AssignmentCreate(ORMBase):
    driver_id: int
    vehicle_id: int
    assigned_from: date
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.assigned_from > date.today().replace(year=self.assigned_from.year + 10):
            raise ValueError("assigned_from is unreasonably far in the future")
        return self


class AssignmentEnd(ORMBase):
    assigned_to: date


class AssignmentRead(ORMBase):
    id: int
    driver_id: int
    vehicle_id: int
    assigned_from: date
    assigned_to: datetime | None = None
    notes: str
    created_at: datetime
