"""Transport abstraction: how frames physically travel.

SimulationTransport is in-process (no hardware). SerialTransport speaks over
a USB serial port (pyserial is only imported when actually used, so the
backend runs on machines without serial support). WifiTransport is a stub
documenting the future contract - Phase 11+ implements it.
"""

from __future__ import annotations

import queue
from abc import ABC, abstractmethod

from app.hal.protocol import Message, ProtocolError, decode_frame, encode_message


class BaseTransport(ABC):
    """A transport carries frames both ways and never interprets them."""

    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def send(self, msg: Message) -> None: ...

    @abstractmethod
    def receive(self, timeout: float | None = None) -> Message | None:
        """Return the next Message, or None on timeout/no data."""


class SimulationTransport(BaseTransport):
    """In-memory loopback. A test (or the simulator) queues frames that a
    DeviceManager later reads - no hardware required."""

    def __init__(self) -> None:
        self.incoming: queue.Queue[Message] = queue.Queue()
        self.sent: list[Message] = []
        self.is_open = False

    def open(self) -> None:
        self.is_open = True

    def close(self) -> None:
        self.is_open = False

    def send(self, msg: Message) -> None:
        if not self.is_open:
            raise ProtocolError("transport is not open")
        self.sent.append(msg)

    def receive(self, timeout: float | None = None) -> Message | None:
        try:
            return self.incoming.get(timeout=timeout)
        except queue.Empty:
            return None

    # Test/simulator helper: pretend the device emitted a frame.
    def inject_from_device(self, msg: Message) -> None:
        self.incoming.put(msg)


class SerialTransport(BaseTransport):
    """USB serial transport. Requires pyserial; raises a clear error when
    the dependency or the port is missing."""

    def __init__(self, port: str, baudrate: int = 115200) -> None:
        self.port = port
        self.baudrate = baudrate
        self._buffer = b""
        self._serial: object | None = None

    def open(self) -> None:
        try:
            import serial  # pyserial - imported lazily
        except ImportError as exc:  # pragma: no cover - depends on env
            raise ProtocolError(
                "pyserial is not installed; run 'pip install pyserial' to use real hardware"
            ) from exc
        try:
            self._serial = serial.Serial(self.port, self.baudrate, timeout=0.2)
        except Exception as exc:
            raise ProtocolError(f"cannot open serial port {self.port}: {exc}") from exc

    def close(self) -> None:
        if self._serial is not None:
            self._serial.close()  # type: ignore[attr-defined]
            self._serial = None

    def send(self, msg: Message) -> None:
        if self._serial is None:
            raise ProtocolError("serial transport is not open")
        self._serial.write(msg.to_frame().encode())  # type: ignore[attr-defined]

    def receive(self, timeout: float | None = None) -> Message | None:
        if self._serial is None:
            raise ProtocolError("serial transport is not open")
        data = self._serial.read(256)  # type: ignore[attr-defined]
        self._buffer += data
        while b"\n" in self._buffer:
            line, _, rest = self._buffer.partition(b"\n")
            self._buffer = rest
            try:
                return decode_frame(line.decode(errors="replace"))
            except ProtocolError:
                continue  # skip garbage lines, never crash the reader
        return None


class WifiTransport(BaseTransport):
    """Reserved for a future ESP32 Wi-Fi link (TCP/WebSocket). Constructing
    it raises, so nothing pretends to work before it is implemented."""

    def __init__(self, host: str, port: int) -> None:
        raise ProtocolError(
            "Wi-Fi transport arrives in a later phase; use 'simulation' or 'serial' for now"
        )

    def open(self) -> None:  # pragma: no cover - unreachable
        ...

    def close(self) -> None:  # pragma: no cover - unreachable
        ...

    def send(self, msg: Message) -> None:  # pragma: no cover - unreachable
        ...

    def receive(self, timeout: float | None = None) -> Message | None:  # pragma: no cover
        return None
