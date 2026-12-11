/*
 * Driver Safety & Fleet Management - ESP32 sensor node
 * (This file mirrors backend/app/hal/firmware_source.py; that module is the
 * canonical source so tests can assert on protocol fields.)
 *
 * Wiring:
 *   MQ-3 AO  -> GPIO 34 (ADC1_CH6, input-only)    MQ-3 VCC -> 5V (heater ~150mA)
 *   NEO-6M TX -> GPIO 16 (RX2)                    NEO-6M RX -> GPIO 17 (optional)
 *   Buzzer +  -> GPIO 25 through an NPN transistor (2N2222) + 1k base resistor
 *   Common GND; board powered over USB 5V. Never power the MQ-3 heater from 3V3.
 *
 * Flash with Arduino IDE or:  arduino-cli upload --board esp32:esp32:esp32 sketch.ino
 */
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HardwareSerial.h>

#define SIMULATE_MODE 1
#define MQ3_PIN 34
#define BUZZER_PIN 25
#define GPS_RX 16
#define GPS_TX 17
#define MQ3_WARMUP_SECONDS 60

HardwareSerial GpsSerial(2);
StaticJsonDocument<512> doc;
unsigned long mq3LastMs = 0, gpsLastMs = 0, bootMs = 0;
uint32_t seq = 0;
bool warmupDone = false;

void sendHello() {
  doc.clear();
  doc["type"] = "hello";
  doc["device_id"] = "esp32-001";
  doc["firmware"] = "0.1.0";
  JsonArray sensors = doc.createNestedArray("sensors");
  sensors.add("mq3"); sensors.add("gps"); sensors.add("buzzer");
  serializeJson(doc, Serial); Serial.println();
}

void sendMq3Reading() {
  doc.clear();
  doc["type"] = "mq3_reading"; doc["seq"] = seq++;
#if SIMULATE_MODE
  static float raw = 102.0;
  raw += random(-30, 30) / 10.0;
  doc["raw"] = raw;
#else
  doc["raw"] = analogRead(MQ3_PIN);
#endif
  doc["warmup_done"] = warmupDone;
  doc["calibrated"] = false;
  serializeJson(doc, Serial); Serial.println();
}

void sendGpsFix() {
  doc.clear();
  doc["type"] = "gps_fix"; doc["seq"] = seq++;
#if SIMULATE_MODE
  doc["lat"] = 17.445 + (random(0, 100) / 100000.0);
  doc["lng"] = 78.362 + (random(0, 100) / 100000.0);
  doc["speed_kmh"] = random(0, 600) / 10.0;
  doc["satellites"] = random(6, 11);
#else
  doc["lat"] = nullptr; doc["lng"] = nullptr;
  doc["speed_kmh"] = nullptr; doc["satellites"] = 0;
#endif
  serializeJson(doc, Serial); Serial.println();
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
  if (!warmupDone && now - bootMs > MQ3_WARMUP_SECONDS * 1000UL) warmupDone = true;
  if (now - mq3LastMs > 2000) { mq3LastMs = now; sendMq3Reading(); }
  if (now - gpsLastMs > 5000) { gpsLastMs = now; sendGpsFix(); }
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    StaticJsonDocument<256> incoming;
    if (!deserializeJson(incoming, line)) {
      const char* type = incoming["type"];
      if (type && strcmp(type, "buzzer") == 0) {
        doc.clear();
        doc["type"] = "buzzer_ack"; doc["seq"] = seq++;
        doc["pattern"] = incoming["pattern"] | "short_beep"; doc["ok"] = true;
        serializeJson(doc, Serial); Serial.println();
      } else if (type && strcmp(type, "ping") == 0) {
        doc.clear(); doc["type"] = "ping"; doc["seq"] = seq++;
        serializeJson(doc, Serial); Serial.println();
      }
    }
  }
}
