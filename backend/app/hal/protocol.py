"""JSON message protocol spoken between the backend HAL and the ESP32.

Every frame is a single line of JSON terminated by '\n'. Direction is shown
as device->host or host->device. Unknown message types must be ACKed with
an error frame, never crash either side.

device->host:
  {"type":"hello","device_id":"esp32-001","firmware":"0.1.0","sensors":["mq3","gps","buzzer"]}
  {"type":"mq3_reading","seq":12,"raw":120.5,"warmup_done":true,"calibrated":false,"ts":1700000000}
  {"type":"gps_fix","seq":13,"lat":17.44,"lng":78.36,"speed_kmh":42.5,"satellites":8,"ts":...}
  {"type":"buzzer_ack","seq":14,"pattern":"short_beep","ok":true}
  {"type":"sensor_failure","sensor":"mq3","detail":"heater circuit open"}
  {"type":"ping","ts":...}

host->device:
  {"type":"ping"}
  {"type":"buzzer","pattern":"short_beep"}
  {"type":"mq3_config","warmup_seconds":60,"threshold_raw":150.0}

All numeric readings are raw prototype values (MQ-3 vapour in arbitrary ADC
units). Nothing in this protocol computes BAC.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

MAX_MESSAGE_BYTES = 4096  # guard against garbage on a noisy serial line
KNOWN_DEVICE_TYPES = {"hello", "mq3_reading", "gps_fix", "buzzer_ack", "sensor_failure", "ping"}


class ProtocolError(Exception):
    """Raised when a frame cannot be parsed or fails validation."""


@dataclass
class Message:
    type: str
    seq: int | None = None
    device_id: str | None = None
    fields: dict[str, Any] = field(default_factory=dict)

    def to_frame(self) -> str:
        payload: dict[str, Any] = {"type": self.type}
        if self.seq is not None:
            payload["seq"] = self.seq
        if self.device_id is not None:
            payload["device_id"] = self.device_id
        payload.update(self.fields)
        line = json.dumps(payload, separators=(",", ":"))
        if len(line.encode()) > MAX_MESSAGE_BYTES:
            raise ProtocolError("message exceeds maximum frame size")
        return line + "\n"

    @staticmethod
    def from_frame(line: str) -> "Message":
        line = line.strip()
        if not line:
            raise ProtocolError("empty frame")
        if len(line.encode()) > MAX_MESSAGE_BYTES:
            raise ProtocolError("frame exceeds maximum size")
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ProtocolError(f"invalid JSON: {exc}") from exc
        if not isinstance(raw, dict) or "type" not in raw:
            raise ProtocolError("frame must be a JSON object with a 'type' field")
        msg_type = raw.pop("type")
        if not isinstance(msg_type, str):
            raise ProtocolError("'type' must be a string")
        msg = Message(type=msg_type)
        msg.seq = raw.pop("seq", None)
        msg.device_id = raw.pop("device_id", None)
        msg.fields = raw
        return msg


def encode_message(msg_type: str, *, seq: int | None = None, device_id: str | None = None, **fields: Any) -> str:
    return Message(type=msg_type, seq=seq, device_id=device_id, fields=fields).to_frame()


def decode_frame(line: str) -> Message:
    return Message.from_frame(line)
