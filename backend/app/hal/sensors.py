"""Sensor interfaces over the HAL: MQ-3 screening, GPS fixes, buzzer.

Each sensor collects frames from a DeviceManager into a thread-safe record
and exposes honest accessors: values are returned only when actually
received - absence returns None, never zero, never a fabricated pass.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from app.hal.device_manager import DeviceManager
from app.hal.protocol import Message


@dataclass
class Mq3Reading:
    raw: float
    warmup_done: bool
    calibrated: bool
    received_at: float


@dataclass
class GpsFix:
    latitude: float | None
    longitude: float | None
    speed_kmh: float | None
    satellites: int | None
    received_at: float


@dataclass
class SensorRecord:
    mq3_readings: list[Mq3Reading] = field(default_factory=list)
    gps_fixes: list[GpsFix] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    buzzer_acks: list[dict] = field(default_factory=list)
    last_ping: float | None = None


class SensorHub:
    """Subscribes to a DeviceManager's frames and keeps per-sensor records."""

    def __init__(self, manager: DeviceManager) -> None:
        self.manager = manager
        self.record = SensorRecord()
        self._lock = threading.Lock()
        manager.on("mq3_reading", self._on_mq3)
        manager.on("gps_fix", self._on_gps)
        manager.on("sensor_failure", self._on_failure)
        manager.on("buzzer_ack", self._on_buzzer_ack)
        manager.on("ping", self._on_ping)

    # ---- device -> host handlers ----
    def _on_mq3(self, msg: Message) -> None:
        raw = msg.fields.get("raw")
        if raw is None:
            return  # a frame without a value is ignored, never zero-filled
        with self._lock:
            self.record.mq3_readings.append(
                Mq3Reading(
                    raw=float(raw),
                    warmup_done=bool(msg.fields.get("warmup_done", False)),
                    calibrated=bool(msg.fields.get("calibrated", False)),
                    received_at=time.time(),
                )
            )

    def _on_gps(self, msg: Message) -> None:
        def maybe(field_name: str) -> float | int | None:
            value = msg.fields.get(field_name)
            return None if value is None else value

        with self._lock:
            self.record.gps_fixes.append(
                GpsFix(
                    latitude=maybe("lat"),
                    longitude=maybe("lng"),
                    speed_kmh=maybe("speed_kmh"),
                    satellites=maybe("satellites"),
                    received_at=time.time(),
                )
            )

    def _on_failure(self, msg: Message) -> None:
        with self._lock:
            self.record.failures.append(dict(msg.fields, received_at=time.time()))

    def _on_buzzer_ack(self, msg: Message) -> None:
        with self._lock:
            self.record.buzzer_acks.append(dict(msg.fields, received_at=time.time()))

    def _on_ping(self, msg: Message) -> None:
        with self._lock:
            self.record.last_ping = time.time()

    # ---- honest accessors ----
    def latest_mq3(self) -> Mq3Reading | None:
        with self._lock:
            return self.record.mq3_readings[-1] if self.record.mq3_readings else None

    def latest_gps(self) -> GpsFix | None:
        with self._lock:
            return self.record.gps_fixes[-1] if self.record.gps_fixes else None

    def latest_screening_snapshot(self) -> dict:
        """What the screening service needs: the latest raw value plus whether
        the device is ready. Missing fields stay None."""
        reading = self.latest_mq3()
        return {
            "raw_reading": reading.raw if reading else None,
            "warmup_ok": reading.warmup_done if reading else False,
            "calibrated": reading.calibrated if reading else False,
            "sample_count": len(self.record.mq3_readings) if reading else 0,
            "has_data": reading is not None,
        }
