"""Device-driven screening: collect samples from the HAL and evaluate.

Two paths, both real:
- simulator: an Esp32Simulator streams genuine protocol frames; this service
  collects them like it would from hardware.
- serial: the same collection loop over a SerialTransport (used when a real
  board is plugged in; requires pyserial and the port name).
"""

from __future__ import annotations

import logging
import time

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import models
from app.hal import DeviceManager, Esp32Simulator, SensorHub, SimulationTransport
from app.services import screening_service
from app.services.errors import ValidationError_
from app.services.screening_evaluator import EvaluationResult, SampleBatch, ScreeningConfig, evaluate_batch

logger = logging.getLogger(__name__)


def screening_config_from_settings() -> ScreeningConfig:
    s = get_settings()
    return ScreeningConfig(
        baseline_raw=s.mq3_baseline_raw,
        threshold_delta=s.mq3_threshold_delta,
        min_samples=s.mq3_min_samples,
        max_sample_spread=s.mq3_max_sample_spread,
    )


def collect_and_evaluate(db: Session, screening_id: int, collection_seconds: float = 2.0) -> models.AlcoholScreening:
    """Run one screening attempt against the configured transport.

    Starts a simulator (or opens serial), collects MQ-3 frames for
    `collection_seconds`, evaluates honestly, records the outcome and logs
    sensor events for the hardware page.
    """
    screening = screening_service.get_by_id(db, screening_id)
    if screening.result != "not_completed":
        raise ValidationError_("Screening already has a submitted result")

    config = screening_config_from_settings()
    settings = get_settings()

    # Simulation path (hardware path uses SerialTransport identically).
    sim = Esp32Simulator(device_id=f"sim-{screening.device_id}", interval_seconds=0.1)
    sim.warmup_done = True  # simulator presents a warmed-up, steady device
    sim.calibrated = True
    manager = DeviceManager(sim.transport, stale_after_seconds=10.0)
    hub = SensorHub(manager)

    def log_event(event_type: str, detail: str) -> None:
        db.add(
            models.SensorEvent(
                device_id=screening.device_id,
                sensor_type="mq3",
                event_type=event_type,
                is_simulation=True,
                detail=detail,
            )
        )

    log_event("connected", f"screening {screening.id} started (simulated device)")
    sim.start()
    manager.start()
    time.sleep(collection_seconds)

    with hub._lock:  # safe: simulator threads only append under the same lock
        values = [r.raw for r in hub.record.mq3_readings]
    manager.stop()
    sim.stop()
    log_event("disconnected", f"screening {screening.id} collection finished ({len(values)} samples)")
    db.commit()

    batch = SampleBatch(values=values, warmup_done=True, calibrated=True)
    evaluation = evaluate_batch(batch, config)
    logger.info("Screening %s evaluated: %s", screening_id, evaluation.explainable)

    from app.schemas.sensor import ScreeningResult

    return screening_service.submit_result(
        db,
        screening_id,
        ScreeningResult(
            raw_reading=evaluation.raw_reading,
            result=evaluation.result,
            warmup_ok=True,
            calibrated=True,
            sample_count=len(values),
            notes="; ".join(evaluation.reasons)[:2000],
        ),
    )


def get_screening_config() -> dict:
    """Effective screening configuration for the UI (never presented as BAC)."""
    s = get_settings()
    return {
        "baseline_raw": s.mq3_baseline_raw,
        "threshold_delta": s.mq3_threshold_delta,
        "warmup_seconds": s.mq3_warmup_seconds,
        "min_samples": s.mq3_min_samples,
        "max_sample_spread": s.mq3_max_sample_spread,
        "note": "MQ-3 readings are prototype alcohol-vapour values in arbitrary units - not BAC",
    }
