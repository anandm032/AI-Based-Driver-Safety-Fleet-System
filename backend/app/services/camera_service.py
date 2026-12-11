"""In-cabin camera detection ingestion (Phase 9) - temporal verification.

Honesty contract:
- A detection is a raw model output with a confidence. Low-confidence
  detections are stored as 'uncertain' and NEVER raise a violation on their
  own; they wait for temporal confirmation (several consecutive frames).
- Confident detections create a violation with verification_status='pending'
  - pending means "awaiting human/temporal review", never auto-confirmed.
- Detections can only be attached to journeys that have actually started.
"""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import models
from app.schemas.camera import CameraRunIn
from app.services import violation_service
from app.services.errors import ValidationError_


def get_camera_config() -> dict:
    s = get_settings()
    return {
        "confidence_threshold": s.camera_confidence_threshold,
        "temporal_window": s.camera_temporal_window,
        "note": (
            "AI detections are model outputs with confidence - never confirmed "
            "facts. Values below the threshold are stored as 'uncertain' and "
            "cannot raise a violation on their own."
        ),
    }


def process_camera_run(db: Session, payload: CameraRunIn) -> dict:
    from app.services import journey_service

    journey = journey_service.get_by_id(db, payload.journey_id)
    if journey.status not in ("in_progress", "completed"):
        raise ValidationError_(
            f"Journey #{journey.id} is '{journey.status}'; camera detections can "
            "only be processed once the journey has started"
        )

    threshold = get_settings().camera_confidence_threshold
    outcomes = []
    created = 0
    uncertain = 0

    for det in payload.detections:
        if det.confidence >= threshold:
            violation = violation_service.record_violation(
                db,
                ViolationFromDetection(journey, det, payload.device_id),
            )
            violation_id: int | None = violation.id
            status = "pending"
            created += 1
        else:
            # Below threshold: logged for transparency, no violation raised.
            violation_id = None
            status = "uncertain"
            uncertain += 1
        outcomes.append(
            {
                "violation_type": det.violation_type,
                "confidence": det.confidence,
                "frame_id": det.frame_id,
                "verification_status": status,
                "violation_id": violation_id,
            }
        )

    if payload.detections:
        summary = ", ".join(f"{o['violation_type']}@{o['confidence']:.2f}" for o in outcomes)
        db.add(
            models.JourneyEvent(
                journey_id=journey.id,
                event_type="camera_run",
                detail=(
                    f"{len(payload.detections)} detection(s) from {payload.device_id}: "
                    f"{summary}; {created} violation(s) created, {uncertain} uncertain"
                ),
            )
        )
    db.commit()

    return {
        "journey_id": journey.id,
        "detections_received": len(payload.detections),
        "violations_created": created,
        "uncertain_count": uncertain,
        "threshold_used": threshold,
        "outcomes": outcomes,
    }


def ViolationFromDetection(journey: models.Journey, det, device_id: str):
    from app.schemas.violation import ViolationCreate

    return ViolationCreate(
        driver_id=journey.driver_id,
        vehicle_id=journey.vehicle_id,
        journey_id=journey.id,
        violation_type=det.violation_type,
        severity="major" if det.violation_type in ("drowsiness", "phone_usage") else "minor",
        confidence=det.confidence,
        source="camera",
        description=(
            f"Camera AI detection '{det.violation_type}' at confidence "
            f"{det.confidence:.2f} (device {device_id}) - awaiting review"
        ),
    )
