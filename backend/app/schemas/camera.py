"""Schemas for in-cabin camera detection ingestion (Phase 9).

A detection is a raw MODEL OUTPUT, never a confirmed fact. The confidence
travels with it, and the service decides pending vs uncertain - the API can
never mark a detection verified on the way in.
"""

from pydantic import Field, field_validator

from app.schemas.common import ORMBase
from app.schemas.violation import VIOLATION_TYPES

# Overspeed comes from GPS, not the camera; every other type is visual.
CAMERA_VIOLATION_TYPES = tuple(t for t in VIOLATION_TYPES if t != "overspeed")


class CameraDetectionIn(ORMBase):
    violation_type: str
    confidence: float = Field(ge=0.0, le=1.0)
    frame_id: str = Field(default="", max_length=64)

    @field_validator("violation_type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        if v not in CAMERA_VIOLATION_TYPES:
            raise ValueError(f"violation_type must be one of {CAMERA_VIOLATION_TYPES}")
        return v


class CameraRunIn(ORMBase):
    """One camera processing run over a journey (batch of frame detections)."""

    journey_id: int
    detections: list[CameraDetectionIn] = Field(max_length=100)
    device_id: str = Field(default="simulated-camera", max_length=50)
    is_simulation: bool = True


class DetectionOutcome(ORMBase):
    violation_type: str
    confidence: float
    frame_id: str
    verification_status: str  # pending | uncertain
    violation_id: int | None


class CameraRunRead(ORMBase):
    journey_id: int
    detections_received: int
    violations_created: int
    uncertain_count: int
    threshold_used: float
    outcomes: list[DetectionOutcome]


class CameraConfigRead(ORMBase):
    confidence_threshold: float
    note: str
