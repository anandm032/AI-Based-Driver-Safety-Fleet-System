from datetime import date, datetime

from pydantic import Field

from app.schemas.common import ORMBase


class SafetyScoreRead(ORMBase):
    id: int
    driver_id: int
    score: float
    period_start: date
    period_end: date
    total_violations: int
    critical_flags: int
    component_breakdown: str
    created_at: datetime
