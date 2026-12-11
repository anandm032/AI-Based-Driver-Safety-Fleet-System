"""AI camera foundation (Phase 9): detector abstraction + simulated camera.

Design:
- `CameraDetector` is the interface every detector implements.
- `YoloDetector` is an honest stub: it requires ultralytics + a weights file
  and refuses to construct without them - it never fakes results.
- `SimulatedCamera` produces plausible detections WITH varying confidence
  (including deliberately low-confidence ones) so the temporal-verification
  and uncertain-detection paths can be exercised end to end without a GPU.
"""

from __future__ import annotations

import random
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Detection:
    violation_type: str
    confidence: float
    frame_id: str


class CameraDetector(Protocol):
    def detect_frame(self, frame_id: str) -> list[Detection]: ...


class YoloDetector:
    """Real detector path. Requires ultralytics + trained weights; refuses to
    run otherwise (no fake inference)."""

    REQUIRED_TYPES = {"phone_usage", "drowsiness", "distraction", "smoking", "seatbelt"}

    def __init__(self, weights_path: str, confidence_threshold: float = 0.75) -> None:
        try:
            from ultralytics import YOLO  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics is not installed - the YOLO detector cannot run. "
                "Use the SimulatedCamera or install dependencies."
            ) from exc
        import os

        if not weights_path or not os.path.exists(weights_path):
            raise RuntimeError(
                f"YOLO weights not found at '{weights_path}'. Train or obtain "
                "in-cabin weights, then set CAMERA_WEIGHTS_PATH."
            )
        self._model = None  # loaded lazily by the local runtime
        self.weights_path = weights_path
        self.confidence_threshold = confidence_threshold

    def detect_frame(self, frame_id: str) -> list[Detection]:
        raise RuntimeError(
            "Inference runs on the local AI runtime only - never in the sandbox/preview."
        )


class SimulatedCamera:
    """Streams batches of simulated detections with realistic confidence
    spread. Deterministic when seeded, so demos and tests are reproducible."""

    def __init__(self, seed: int | None = 42) -> None:
        self._rng = random.Random(seed)
        self._frame_no = 0

    def next_frame_id(self) -> str:
        self._frame_no += 1
        return f"sim-frame-{self._frame_no:05d}"

    def detect_frame(self, frame_id: str) -> list[Detection]:
        # One detection per frame, sometimes deliberately uncertain.
        kind = self._rng.choice(["phone_usage", "drowsiness", "distraction", "smoking", "seatbelt"])
        if self._rng.random() < 0.35:
            confidence = round(self._rng.uniform(0.30, 0.70), 2)  # below gate
        else:
            confidence = round(self._rng.uniform(0.78, 0.97), 2)
        return [Detection(violation_type=kind, confidence=confidence, frame_id=frame_id)]


def default_simulated_camera() -> SimulatedCamera:
    return SimulatedCamera()
