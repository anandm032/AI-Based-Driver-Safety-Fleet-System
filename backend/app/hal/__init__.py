"""Hardware abstraction layer (HAL) for the ESP32 sensor node.

Layers:
- protocol.py   : newline-delimited JSON frames (single source of truth)
- transport.py  : simulation / USB serial / (future) Wi-Fi
- device_manager.py: connection state, background reader, dispatch
- sensors.py    : MQ-3 / GPS / buzzer accessors with honest None handling
- simulator.py  : in-process ESP32 simulator for tests and demos
- firmware_source.py: the matching Arduino sketch source
"""

from app.hal.device_manager import DeviceManager, DeviceState
from app.hal.protocol import Message, ProtocolError, decode_frame, encode_message
from app.hal.sensors import SensorHub
from app.hal.simulator import Esp32Simulator
from app.hal.transport import (
    BaseTransport,
    SerialTransport,
    SimulationTransport,
    WifiTransport,
)

__all__ = [
    "BaseTransport",
    "DeviceManager",
    "DeviceState",
    "Esp32Simulator",
    "Message",
    "ProtocolError",
    "SensorHub",
    "SerialTransport",
    "SimulationTransport",
    "WifiTransport",
    "decode_frame",
    "encode_message",
]
