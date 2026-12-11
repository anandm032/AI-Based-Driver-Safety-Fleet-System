# ESP32 Hardware Guide (develop-before-purchase)

The system is designed so that every hardware path is testable in simulation first. Nothing below requires the physical parts; when you buy them, the same code paths run unchanged over USB serial.

## Bill of materials (when purchasing)

| Item | Purpose | Notes |
|------|---------|-------|
| ESP32 DevKit V1 (30-pin) | Main controller | Any WROOM-32 board |
| MQ-3 alcohol sensor module | Prototype vapour screening | Analog output module, **not** a certified breathalyser |
| NEO-6M GPS module | Location + speed | 9600 baud UART, comes with passive antenna |
| Active buzzer 5V | Audio warnings | Driven via NPN transistor |
| 2N2222 NPN + 1kΩ resistor | Buzzer driver | GPIO cannot drive the buzzer directly |
| Breadboard + jumpers | Assembly | |

## Wiring

```
MQ-3 module:
  VCC -> 5V (heater draws ~150mA; do NOT use the 3V3 pin)
  GND -> GND
  AO  -> GPIO 34 (ADC1_CH6, input-only pin)

NEO-6M GPS:
  VCC -> 3V3
  GND -> GND
  TX  -> GPIO 16 (ESP32 RX2)

Buzzer:
  +   -> 2N2222 collector; emitter -> GND
  GPIO 25 -> 1kΩ -> 2N2222 base
```

Power everything from USB (5V) while bench-testing. The MQ-3 heater needs a stable 5V supply - brown-outs cause bogus readings.

## Sensor data format (newline-delimited JSON at 115200 baud)

Device -> host:
```json
{"type":"hello","device_id":"esp32-001","firmware":"0.1.0","sensors":["mq3","gps","buzzer"]}
{"type":"mq3_reading","seq":12,"raw":120.5,"warmup_done":true,"calibrated":false,"ts":1700000000}
{"type":"gps_fix","seq":13,"lat":17.44,"lng":78.36,"speed_kmh":42.5,"satellites":8,"ts":1700000001}
{"type":"buzzer_ack","seq":14,"pattern":"short_beep","ok":true}
{"type":"sensor_failure","sensor":"mq3","detail":"heater circuit open"}
```

Host -> device:
```json
{"type":"ping"}
{"type":"buzzer","pattern":"short_beep"}
{"type":"mq3_config","warmup_seconds":60,"threshold_raw":150.0}
```

Unknown frames are ACKed or skipped - neither side crashes on garbage.

## Calibration (important, do not skip)

1. **Burn-in:** power a new MQ-3 for 24-48 hours before first use.
2. **Warm-up:** every session, wait for the sensor to stabilise (`warmup_done: true`, default 60 s). Readings before warm-up are ignored by the backend - they cannot produce a `pass`.
3. **Baseline R0:** in clean air, record the average raw value. This becomes the device's baseline; store it in configuration per device.
4. **Screening threshold:** `threshold_raw` is a *relative* increase above that baseline. It is configured per device after calibration - the system never assumes a universal threshold.

> Honesty: MQ-3 raw values are alcohol-vapour indications in arbitrary ADC units. They are recorded as screening results (pass/failed/inconclusive/not-completed) for a pre-journey gate. They are **not** BAC values and cannot establish legal intoxication.

## Testing before purchase

```bash
cd backend
python scripts/simulate_esp32.py --duration 10      # protocol + manager end-to-end
pytest tests/test_hal.py -v                          # HAL unit tests
```

With real hardware: `pip install pyserial`, then point a `SerialTransport("COM3"|" /dev/ttyUSB0")` at the board - the `DeviceManager` code path is identical.

## Firmware

`firmware/esp32_sensor_node/esp32_sensor_node.ino` — flash with Arduino IDE (`ESP32 Dev Module` board) or `arduino-cli`. It implements the exact protocol above; `SIMULATE_MODE 1` generates fake readings so the flashed board can be tested without sensors attached.
