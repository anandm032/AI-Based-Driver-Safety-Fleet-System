"""Standalone ESP32 simulator runner.

Speaks the real protocol over a PTY-style loop so you can watch frames and
validate the pipeline before buying hardware.

    cd backend
    python scripts/simulate_esp32.py --duration 10
"""

import argparse
import time

from app.hal import Esp32Simulator, DeviceManager, SensorHub


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the in-process ESP32 simulator")
    parser.add_argument("--duration", type=float, default=10.0, help="seconds to run")
    args = parser.parse_args()

    sim = Esp32Simulator(interval_seconds=0.3)
    manager = DeviceManager(sim.transport)
    hub = SensorHub(manager)

    received: list[tuple[str, dict]] = []

    def record(msg_type: str):
        def handler(msg):
            received.append((msg_type, dict(msg.fields)))

        return handler

    manager.on("mq3_reading", record("mq3_reading"))
    manager.on("gps_fix", record("gps_fix"))
    manager.on("hello", record("hello"))

    sim.start()
    manager.start()
    time.sleep(args.duration)

    manager.stop()
    sim.stop()

    print(f"Frames received: {len(received)}")
    for msg_type, fields in received[:8]:
        print(f"  {msg_type}: {fields}")
    snapshot = hub.latest_screening_snapshot()
    print("Screening snapshot:", snapshot)
    print("GPS fixes seen:", len(hub.record.gps_fixes))
    print("Simulator OK" if received else "No frames received - simulator FAILED")


if __name__ == "__main__":
    main()
