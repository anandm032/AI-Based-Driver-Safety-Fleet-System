"""HAL tests: protocol, simulator device, manager lifecycle, sensor hub.

These run with no hardware and no pyserial installed.
"""

import time
from app.hal import (
    DeviceManager,
    Esp32Simulator,
    Message,
    ProtocolError,
    SensorHub,
    SimulationTransport,
    decode_frame,
    encode_message,
)


# ---- protocol ----
def test_roundtrip_frame():
    frame = encode_message("mq3_reading", seq=7, device_id="d1", raw=120.5, warmup_done=True)
    assert frame.endswith("\n")
    msg = decode_frame(frame)
    assert msg.type == "mq3_reading"
    assert msg.seq == 7
    assert msg.device_id == "d1"
    assert msg.fields["raw"] == 120.5
    assert msg.fields["warmup_done"] is True


def test_invalid_frames_rejected():
    for bad in ["", "not json", '{"no_type": 1}', "[1,2,3]"]:
        try:
            decode_frame(bad)
            raise AssertionError(f"should have raised for {bad!r}")
        except ProtocolError:
            pass


def test_oversized_frame_rejected():
    huge = '{"type":"x","data":"' + "A" * 5000 + '"}'
    try:
        decode_frame(huge)
        raise AssertionError("oversized frame accepted")
    except ProtocolError:
        pass


# ---- simulator end-to-end ----
def test_simulator_streams_and_manager_tracks():
    sim = Esp32Simulator(interval_seconds=0.05)
    manager = DeviceManager(sim.transport, stale_after_seconds=5.0)
    hub = SensorHub(manager)

    hellos = []
    manager.on("hello", lambda msg: hellos.append(msg))

    sim.start()
    manager.start()
    time.sleep(0.6)  # let several frames flow
    active_state = manager.snapshot
    manager.stop()
    sim.stop()

    assert active_state.connected
    assert active_state.device_id == "sim-esp32-001"
    assert not manager.snapshot.connected
    assert len(hellos) == 1
    assert hellos[0].fields["firmware"] == "sim-0.1.0"

    mq3 = hub.latest_mq3()
    assert mq3 is not None and mq3.warmup_done
    gps = hub.latest_gps()
    assert gps is not None
    # GPS fixes may omit speed; the accessor keeps None (never zero)
    fixes_with_speed = [f for f in hub.record.gps_fixes if f.speed_kmh is not None]
    assert len(fixes_with_speed) > 0 or gps.speed_kmh is None


def test_simulator_buzzer_ack():
    sim = Esp32Simulator(interval_seconds=0.05)
    manager = DeviceManager(sim.transport)
    hub = SensorHub(manager)

    sim.start()
    manager.start()

    # Wire the simulator to respond to host commands like the firmware does.
    def fake_firmware_buzzer(msg: Message) -> None:
        sim.transport.inject_from_device(
            Message(type="buzzer_ack", fields={"pattern": msg.fields["pattern"], "ok": True})
        )

    # Host commands are sent via the transport; the simulator normally runs its
    # own loop, so emulate the reply for this unit test.
    sim.transport.sent.clear()
    manager.buzz("three_beeps")
    fake_firmware_buzzer(manager.transport.sent[-1])
    time.sleep(0.3)

    manager.stop()
    sim.stop()

    assert len(hub.record.buzzer_acks) == 1
    assert hub.record.buzzer_acks[0]["pattern"] == "three_beeps"


# ---- honest absence handling ----
def test_absence_is_not_pass():
    sim = Esp32Simulator()
    manager = DeviceManager(sim.transport)
    hub = SensorHub(manager)
    # Device never started: no data at all.
    snapshot = hub.latest_screening_snapshot()
    assert snapshot["has_data"] is False
    assert snapshot["raw_reading"] is None
    assert snapshot["sample_count"] == 0
    assert snapshot["warmup_ok"] is False


# ---- transport guards ----
def test_transport_requires_open():
    transport = SimulationTransport()
    try:
        transport.send(Message(type="ping"))
        raise AssertionError("send on closed transport accepted")
    except ProtocolError:
        pass


def test_wifi_transport_is_explicitly_unavailable():
    from app.hal import WifiTransport

    try:
        WifiTransport("10.0.0.1", 9000)
        raise AssertionError("wifi transport should refuse construction")
    except ProtocolError:
        pass


# ---- firmware source consistency ----
def test_firmware_speaks_protocol():
    from app.hal.firmware_source import ARDUINO_SKETCH

    for needle in ('"type"] = "hello"', '"type"] = "mq3_reading"', '"type"] = "gps_fix"', '"type"] = "buzzer_ack"'):
        assert needle in ARDUINO_SKETCH, f"firmware missing frame type: {needle}"
    assert "analogRead(MQ3_PIN)" in ARDUINO_SKETCH  # real hardware path exists
