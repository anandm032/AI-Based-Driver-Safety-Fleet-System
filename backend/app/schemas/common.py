"""Shared Pydantic schema helpers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMBase(BaseModel):
    """Base for response schemas built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class Timestamps(ORMBase):
    created_at: datetime
    updated_at: datetime | None = None
