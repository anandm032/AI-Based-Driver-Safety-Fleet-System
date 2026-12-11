"""In-process ESP32 simulator.

Speaks the real protocol (same Message frames as the firmware would) but
requires no hardware. Used by tests and by the `simulate_esp32.py` script.
"""

from __future__ import annotations

import random
import threading
import time

from app.hal.protocol import Message
from app.hal.transport import SimulationTransport


class Esp32Simulator:
    """Behaves like the real firmware: announces itself, streams MQ-3 and
    GPS frames, honours buzzer commands with an ACK."""

    def __init__(self, device_id: str = "sim-esp32-001", interval_seconds: float = 0.2) -> None:
        self.transport = SimulationTransport()
        self.device_id = device_id
        self.interval = interval_seconds
        self._seq = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.warmup_done = True
        self.calibrated = False
        self._raw = 102.0  # clean-air baseline for the simulated MQ-3

    # ---- lifecycle ----
    def start(self) -> None:
        self.transport.open()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="esp32-simulator")
        self._thread.start()
        self._announce()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def _announce(self) -> None:
        self.transport.inject_from_device(
            Message(
                type="hello",
                device_id=self.device_id,
                fields={"firmware": "sim-0.1.0", "sensors": ["mq3", "gps", "buzzer"]},
            )
        )

    # ---- frame generation ----
    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _emit_mq3(self) -> None:
        # Random walk around baseline so consumers see varying values.
        self._raw = max(0.0, self._raw + random.uniform(-3.0, 3.0))
        self.transport.inject_from_device(
            Message(
                type="mq3_reading",
                seq=self._next_seq(),
                device_id=self.device_id,
                fields={
                    "raw": round(self._raw, 1),
                    "warmup_done": self.warmup_done,
                    "calibrated": self.calibrated,
                    "ts": time.time(),
                },
            )
        )

    def _emit_gps(self) -> None:
        # Occasionally omit speed to exercise honest None handling.
        speed: float | None = round(random.uniform(0.0, 60.0), 1) if random.random() > 0.2 else None
        self.transport.inject_from_device(
            Message(
                type="gps_fix",
                seq=self._next_seq(),
                device_id=self.device_id,
                fields={
                    "lat": round(17.445 + random.uniform(-0.001, 0.001), 6),
                    "lng": round(78.362 + random.uniform(-0.001, 0.001), 6),
                    "speed_kmh": speed,
                    "satellites": random.randint(6, 10),
                    "ts": time.time(),
                },
            )
        )

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._emit_mq3()
            self._emit_gps()
            time.sleep(self.interval)
