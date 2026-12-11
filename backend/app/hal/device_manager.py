"""Device manager: owns one ESP32 device end-to-end.

Responsibilities:
- track connection state (connected / disconnected / failed)
- ingest frames from a transport, validate and route them
- emit structured callbacks so upper layers (API, screening service) can
  record readings without touching hardware details
- guarantee that a device that stops talking is marked disconnected after a
  timeout (missing data is never treated as a pass)
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.hal.protocol import KNOWN_DEVICE_TYPES, Message, ProtocolError
from app.hal.transport import BaseTransport

logger = logging.getLogger(__name__)


@dataclass
class DeviceState:
    device_id: str | None = None
    firmware: str | None = None
    sensors: list[str] = field(default_factory=list)
    connected: bool = False
    last_seen: float | None = None
    last_error: str | None = None


Handler = Callable[[Message], None]


class DeviceManager:
    """Drive one device through one transport. Runs a background reader
    thread; handlers are invoked for every valid device frame."""

    def __init__(self, transport: BaseTransport, stale_after_seconds: float = 30.0) -> None:
        self.transport = transport
        self.state = DeviceState()
        self.stale_after = stale_after_seconds
        self._handlers: dict[str, list[Handler]] = {}
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    # ---- lifecycle ----
    def start(self) -> None:
        self.transport.open()
        self._stop.clear()
        self._thread = threading.Thread(target=self._read_loop, daemon=True, name="hal-device-reader")
        self._thread.start()
        logger.info("DeviceManager started on %s", type(self.transport).__name__)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self.transport.close()
        with self._lock:
            self.state.connected = False
        logger.info("DeviceManager stopped")

    # ---- handler registration ----
    def on(self, message_type: str, handler: Handler) -> None:
        self._handlers.setdefault(message_type, []).append(handler)

    def _dispatch(self, msg: Message) -> None:
        for handler in self._handlers.get(msg.type, []):
            try:
                handler(msg)
            except Exception:  # a bad handler must not kill the reader thread
                logger.exception("Handler for %s raised", msg.type)

    # ---- reading ----
    def _read_loop(self) -> None:
        while not self._stop.is_set():
            try:
                msg = self.transport.receive(timeout=0.5)
            except ProtocolError as exc:
                with self._lock:
                    self.state.last_error = str(exc)
                logger.warning("Protocol error from device: %s", exc)
                continue
            if msg is None:
                self._check_stale()
                continue
            with self._lock:
                self.state.last_seen = time.time()
                if msg.type == "hello":
                    self.state.device_id = msg.device_id or self.state.device_id or "unknown"
                    self.state.firmware = msg.fields.get("firmware")
                    self.state.sensors = msg.fields.get("sensors", [])
                    self.state.connected = True
                    self.state.last_error = None
                    logger.info("Device hello: %s fw=%s sensors=%s",
                                self.state.device_id, self.state.firmware, self.state.sensors)
            self._dispatch(msg)

    def _check_stale(self) -> None:
        with self._lock:
            if self.state.connected and self.state.last_seen is not None:
                if time.time() - self.state.last_seen > self.stale_after:
                    self.state.connected = False
                    self.state.last_error = f"no frames for {self.stale_after:.0f}s"
                    logger.warning("Device %s went stale", self.state.device_id)

    # ---- host->device commands ----
    def send_message(self, msg: Message) -> None:
        self.transport.send(msg)

    def ping(self) -> None:
        self.send_message(Message(type="ping"))

    def buzz(self, pattern: str = "short_beep") -> None:
        self.send_message(Message(type="buzzer", fields={"pattern": pattern}))

    @property
    def snapshot(self) -> DeviceState:
        with self._lock:
            return DeviceState(**vars(self.state))
