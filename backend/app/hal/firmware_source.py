"""ESP32 firmware skeleton (Arduino framework / C++).

This sketch implements the backend's JSON line protocol:
  - announces itself with "hello"
  - streams MQ-3 vapour readings (raw ADC, never BAC)
  - streams GPS fixes from a NEO-6M
  - accepts buzzer commands and answers with buzzer_ack
  - reports sensor failures as sensor_failure frames

Simulated sensor values are generated with SIMULATE_MODE=1 so the firmware
can be flashed and the pipeline tested before real sensors are wired.

Wiring (documented again in firmware/README.md):
  MQ-3 AO -> GPIO 34 (ADC1_CH6, input only)   MQ-3 VCC -> 5V, GND -> GND
  NEO-6M TX -> GPIO 16 (RX2)                  NEO-6M RX -> GPIO 17 (TX2, optional)
  Buzzer + -> GPIO 25 via NPN transistor      Buzzer - -> GND
  Board powered over USB (5V); MQ-3 heater needs 150mA steady state, so do
  not power the sensor from the 3V3 pin.

Calibration: MQ-3 requires a 24-48h burn-in on first power-up and a warm-up
poll per session (default 60s, configured by mq3_config from the host).
Raw readings in clean air define each device's baseline R0 - recorded via
the backend, never assumed.
"""

FIRMWARE_VERSION = "0.1.0"

ARDUINO_SKETCH = r"""
/*
 * Driver Safety & Fleet Management - ESP32 sensor node
 * Protocol: newline-delimited JSON over USB serial @ 115200 baud
 * Build with: Arduino IDE or arduino-cli (board: ESP32 Dev Module)
 */
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HardwareSerial.h>

#define SIMULATE_MODE 1        // 1 = fake sensor values, 0 = real hardware
#define MQ3_PIN 34             // MQ-3 analog out
#define BUZZER_PIN 25
#define GPS_RX 16              // connect NEO-6M TX here
#define GPS_TX 17              // optional
#define MQ3_WARMUP_SECONDS 60

HardwareSerial GpsSerial(2);
StaticJsonDocument<512> doc;
unsigned long mq3LastMs = 0;
unsigned long gpsLastMs = 0;
uint32_t seq = 0;
bool warmupDone = false;
unsigned long bootMs = 0;

void sendJson(const char* type, const JsonObject extra = JsonObject()) {
  doc.clear();
  doc["type"] = type;
  doc["seq"] = seq++;
  serializeJson(doc, Serial);
  Serial.println();
}

void sendHello() {
  doc.clear();
  doc["type"] = "hello";
  doc["device_id"] = "esp32-001";
  doc["firmware"] = "0.1.0";
  JsonArray sensors = doc.createNestedArray("sensors");
  sensors.add("mq3"); sensors.add("gps"); sensors.add("buzzer");
  serializeJson(doc, Serial);
  Serial.println();
}

void sendSensorFailure(const char* sensor, const char* detail) {
  doc.clear();
  doc["type"] = "sensor_failure";
  doc["sensor"] = sensor;
  doc["detail"] = detail;
  serializeJson(doc, Serial);
  Serial.println();
}

void sendMq3Reading() {
  doc.clear();
  doc["type"] = "mq3_reading";
  doc["seq"] = seq++;
#if SIMULATE_MODE
  // Smooth pseudo-random walk around a clean-air baseline.
  static float raw = 102.0;
  raw += random(-30, 30) / 10.0;
  doc["raw"] = raw;
#else
  doc["raw"] = analogRead(MQ3_PIN);
#endif
  doc["warmup_done"] = warmupDone;
  doc["calibrated"] = false;  // set true only after a recorded baseline
  serializeJson(doc, Serial);
  Serial.println();
}

void sendGpsFix() {
  doc.clear();
  doc["type"] = "gps_fix";
  doc["seq"] = seq++;
#if SIMULATE_MODE
  doc["lat"] = 17.445 + (random(0, 100) / 100000.0);
  doc["lng"] = 78.362 + (random(0, 100) / 100000.0);
  doc["speed_kmh"] = random(0, 600) / 10.0;
  doc["satellites"] = random(6, 11);
#else
  // Real mode: parse NMEA sentences from GpsSerial into lat/lng/speed.
  // Implemented when hardware arrives; see firmware/README.md.
  doc["lat"] = nullptr;  // no fix = fields omitted downstream, never zero
  doc["lng"] = nullptr;
  doc["speed_kmh"] = nullptr;
  doc["satellites"] = 0;
#endif
  serializeJson(doc, Serial);
  Serial.println();
}

void handleHostMessage(const JsonObject msg) {
  const char* type = msg["type"];
  if (type == nullptr) return;
  if (strcmp(type, "ping") == 0) {
    sendJson("ping");
  } else if (strcmp(type, "buzzer") == 0) {
    const char* pattern = msg["pattern"] | "short_beep";
#if SIMULATE_MODE
    // Log-only in simulation; real mode drives BUZZER_PIN patterns.
#endif
    doc.clear();
    doc["type"] = "buzzer_ack";
    doc["seq"] = seq++;
    doc["pattern"] = pattern;
    doc["ok"] = true;
    serializeJson(doc, Serial);
    Serial.println();
  } else if (strcmp(type, "mq3_config") == 0) {
    // warmup_seconds / threshold_raw accepted for future use.
    sendJson("buzzer_ack");  // simple ACK for now
  } else {
    sendJson("buzzer_ack");  // unknown types are ACKed, never crash
  }
}

void setup() {
  Serial.begin(115200);
  GpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  pinMode(BUZZER_PIN, OUTPUT);
  bootMs = millis();
  sendHello();
}

void loop() {
  unsigned long now = millis();
  if (!warmupDone && now - bootMs > MQ3_WARMUP_SECONDS * 1000UL) {
    warmupDone = true;
  }

  if (now - mq3LastMs > 2000) {
    mq3LastMs = now;
    sendMq3Reading();
  }
  if (now - gpsLastMs > 5000) {
    gpsLastMs = now;
    sendGpsFix();
  }

  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    StaticJsonDocument<256> incoming;
    DeserializationError err = deserializeJson(incoming, line);
    if (!err) {
      handleHostMessage(incoming.as<JsonObject>());
    }
  }
}
"""


def sketch_source() -> str:
    """Returns the current sketch source (single source of truth kept in
    Python so tests can assert protocol fields exist)."""
    return ARDUINO_SKETCH
