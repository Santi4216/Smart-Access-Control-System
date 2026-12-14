/*
 * Smart Access Control System - ESP32-S3 firmware (reconstructed reference version)
 *
 * IMPORTANT: this sketch was written again in December 2026 from the project
 * documentation and the course lab report, because the original sketch was lost.
 * It follows the documented pins, HTTP API, serial commands and behavior, but it
 * is NOT the original code. The servo angles below are starting values that must
 * be calibrated on the real mechanism before use.
 *
 * What it does:
 *   - Reads three limit switches (door, window 1, window 2).
 *   - Moves three servos (door, window 1, window 2) on request.
 *   - Blinks an emergency LED while the door is open.
 *   - Serves a small HTTP API for the desktop application.
 *   - Sends WhatsApp messages through CallMeBot (optional).
 *   - Accepts a few debug commands on the serial port (115200 baud).
 *
 * HTTP API (the paths and values are the ones the desktop application uses):
 *   GET  /estado                          -> {"puerta":"abierta|cerrada","ventana1":...,"ventana2":...,"ip":"..."}
 *   POST /puerta?accion=abrir|cerrar
 *   POST /ventana?numero=1|2&accion=abrir|cerrar
 *
 * Libraries: ESP32Servo (the WiFi, WebServer and HTTPClient libraries come with the ESP32 core).
 * Board: ESP32S3 Dev Module.
 */
#include <WiFi.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ESP32Servo.h>
#include "secrets.h"

// ==================== PINS (as documented) ====================
const int PIN_SENSOR_DOOR    = 16;   // limit switch, INPUT_PULLUP
const int PIN_SENSOR_WINDOW1 = 17;
const int PIN_SENSOR_WINDOW2 = 18;
const int PIN_SERVO_DOOR     = 6;    // PWM
const int PIN_SERVO_WINDOW1  = 4;
const int PIN_SERVO_WINDOW2  = 5;
const int PIN_LED_ALARM      = 9;    // emergency LED

// ==================== SERVO ANGLES: CALIBRATE ON THE REAL MECHANISM ====================
// 90 degrees for opening the door appears in the original architecture notes.
// Every other value is a placeholder. Wrong angles can force the mechanism.
const int ANGLE_OPEN[3]   = {90, 90, 90};   // door, window 1, window 2
const int ANGLE_CLOSED[3] = {0, 0, 0};

// ==================== BEHAVIOR ====================
const unsigned long DEBOUNCE_MS = 50;        // not in the original notes: filters switch bounce
const unsigned long LED_BLINK_MS = 250;
const int WIFI_MAX_ATTEMPTS = 20;            // 20 x 500 ms, then restart (as in the lab report)
const unsigned long WHATSAPP_TIMEOUT_MS = 5000;

// Values of the HTTP protocol expected by the desktop application.
const char* const STATE_OPEN = "abierta";
const char* const STATE_CLOSED = "cerrada";
const char* const ACTION_OPEN = "abrir";
const char* const ACTION_CLOSE = "cerrar";

const char* const NAMES[3] = {"door", "window 1", "window 2"};
const int SENSOR_PINS[3] = {PIN_SENSOR_DOOR, PIN_SENSOR_WINDOW1, PIN_SENSOR_WINDOW2};
const int SERVO_PINS[3] = {PIN_SERVO_DOOR, PIN_SERVO_WINDOW1, PIN_SERVO_WINDOW2};

WebServer server(80);
Servo servos[3];

// Limit switches use inverted logic with the internal pull-up: HIGH = open, LOW = closed.
bool isOpen[3] = {false, false, false};       // debounced state
bool rawOpen[3] = {false, false, false};      // last raw reading
unsigned long rawSince[3] = {0, 0, 0};
bool ledOn = false;

// ==================== HELPERS ====================

String urlEncode(const String& text) {
  const char* hex = "0123456789ABCDEF";
  String out;
  for (const char* p = text.c_str(); *p; p++) {
    unsigned char c = (unsigned char)*p;
    bool plain = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
                 c == '-' || c == '_' || c == '.' || c == '~';
    if (plain) {
      out += (char)c;
    } else {
      out += '%';
      out += hex[c >> 4];
      out += hex[c & 15];
    }
  }
  return out;
}

// Sends a WhatsApp message through CallMeBot. Does nothing if it is not configured.
void sendWhatsApp(const String& message) {
  if (String(WHATSAPP_PHONE).length() == 0 || String(WHATSAPP_API_KEY).length() == 0) {
    return;
  }
  if (WiFi.status() != WL_CONNECTED) {
    return;
  }
  WiFiClientSecure client;
  client.setInsecure();   // the server certificate is not verified (simple, but not secure)
  HTTPClient http;
  http.setTimeout(WHATSAPP_TIMEOUT_MS);
  String url = String("https://api.callmebot.com/whatsapp.php?phone=") + urlEncode(WHATSAPP_PHONE) +
               "&text=" + urlEncode(message) + "&apikey=" + WHATSAPP_API_KEY;
  if (http.begin(client, url)) {
    int code = http.GET();
    Serial.print("WhatsApp HTTP code: ");
    Serial.println(code);
    http.end();
  }
}

// ==================== SENSORS AND ACTUATORS ====================

void readSensors(bool announce) {
  for (int i = 0; i < 3; i++) {
    bool raw = digitalRead(SENSOR_PINS[i]) == HIGH;
    if (raw != rawOpen[i]) {
      rawOpen[i] = raw;
      rawSince[i] = millis();
    } else if (raw != isOpen[i] && millis() - rawSince[i] >= DEBOUNCE_MS) {
      isOpen[i] = raw;
      if (announce) {
        Serial.print(NAMES[i]);
        Serial.println(raw ? " opened" : " closed");
        if (i == 0 && raw) {
          sendWhatsApp("ALERT: door OPEN detected");   // only the door raises an alert
        }
      }
    }
  }
}

void updateAlarmLed() {
  bool shouldBeOn = isOpen[0] && ((millis() / LED_BLINK_MS) % 2 == 0);
  if (shouldBeOn != ledOn) {
    ledOn = shouldBeOn;
    digitalWrite(PIN_LED_ALARM, ledOn ? HIGH : LOW);
  }
}

// Moves a servo and confirms the command by WhatsApp. index: 0 door, 1 window 1, 2 window 2.
void moveDevice(int index, bool open) {
  servos[index].write(open ? ANGLE_OPEN[index] : ANGLE_CLOSED[index]);
  String text = String("Command executed: ") + (open ? "opening " : "closing ") + NAMES[index];
  Serial.println(text);
  sendWhatsApp(text);
}

// ==================== HTTP HANDLERS ====================

void sendJson(int code, const String& body) {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(code, "application/json", body);
}

void sendError(int code, const char* message) {
  sendJson(code, String("{\"error\":\"") + message + "\",\"code\":" + String(code) + "}");
}

void handleStatus() {
  String body = "{";
  body += String("\"puerta\":\"") + (isOpen[0] ? STATE_OPEN : STATE_CLOSED) + "\",";
  body += String("\"ventana1\":\"") + (isOpen[1] ? STATE_OPEN : STATE_CLOSED) + "\",";
  body += String("\"ventana2\":\"") + (isOpen[2] ? STATE_OPEN : STATE_CLOSED) + "\",";
  body += String("\"ip\":\"") + WiFi.localIP().toString() + "\"}";
  sendJson(200, body);
}

// Returns 1 to open, 0 to close, -1 if the "accion" argument is missing or invalid.
int parseAction() {
  if (!server.hasArg("accion")) {
    return -1;
  }
  String action = server.arg("accion");
  if (action == ACTION_OPEN) return 1;
  if (action == ACTION_CLOSE) return 0;
  return -1;
}

void handleDoor() {
  if (!server.hasArg("accion")) {
    sendError(400, "Missing parameter accion");
    return;
  }
  int action = parseAction();
  if (action < 0) {
    sendError(400, "Invalid value for accion");
    return;
  }
  moveDevice(0, action == 1);
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "text/plain", "OK");
}

void handleWindow() {
  if (!server.hasArg("numero") || !server.hasArg("accion")) {
    sendError(400, "Missing parameters numero and accion");
    return;
  }
  String number = server.arg("numero");
  int action = parseAction();
  if ((number != "1" && number != "2") || action < 0) {
    sendError(400, "Invalid value for numero or accion");
    return;
  }
  moveDevice(number == "1" ? 1 : 2, action == 1);
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "text/plain", "OK");
}

void handleNotFound() {
  sendError(404, "Not found");
}

// ==================== SERIAL DEBUG COMMANDS ====================

void printStatus() {
  for (int i = 0; i < 3; i++) {
    Serial.print(NAMES[i]);
    Serial.print(": ");
    Serial.println(isOpen[i] ? "open" : "closed");
  }
}

void printHelp() {
  Serial.println("Commands: pa/pc door open/close, v1a/v1c window 1, v2a/v2c window 2,");
  Serial.println("          estado status, test self test, help this text");
}

// Moves every servo to open and back, and blinks the LED once.
void runSelfTest() {
  for (int i = 0; i < 3; i++) {
    Serial.print("Testing ");
    Serial.println(NAMES[i]);
    servos[i].write(ANGLE_OPEN[i]);
    delay(1000);
    servos[i].write(ANGLE_CLOSED[i]);
    delay(1000);
  }
  digitalWrite(PIN_LED_ALARM, HIGH);
  delay(500);
  digitalWrite(PIN_LED_ALARM, LOW);
  ledOn = false;
  printStatus();
}

void handleSerial() {
  if (!Serial.available()) {
    return;
  }
  String command = Serial.readStringUntil('\n');
  command.trim();
  command.toLowerCase();
  if (command == "pa") moveDevice(0, true);
  else if (command == "pc") moveDevice(0, false);
  else if (command == "v1a") moveDevice(1, true);
  else if (command == "v1c") moveDevice(1, false);
  else if (command == "v2a") moveDevice(2, true);
  else if (command == "v2c") moveDevice(2, false);
  else if (command == "estado") printStatus();
  else if (command == "test") runSelfTest();
  else if (command == "help") printHelp();
  else if (command.length() > 0) Serial.println("Unknown command. Type help.");
}

// ==================== SETUP AND LOOP ====================

void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < WIFI_MAX_ATTEMPTS) {
    delay(500);
    attempts++;
  }
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi connection failed. Restarting.");
    ESP.restart();
  }
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 3; i++) {
    pinMode(SENSOR_PINS[i], INPUT_PULLUP);
  }
  pinMode(PIN_LED_ALARM, OUTPUT);
  digitalWrite(PIN_LED_ALARM, LOW);

  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  for (int i = 0; i < 3; i++) {
    servos[i].attach(SERVO_PINS[i], 500, 2400);   // SG90 pulse range; no initial movement
  }

  // Start from the real state of the switches, without sending alerts.
  for (int i = 0; i < 3; i++) {
    rawOpen[i] = isOpen[i] = digitalRead(SENSOR_PINS[i]) == HIGH;
  }

  connectWiFi();
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());

  server.on("/estado", HTTP_GET, handleStatus);
  server.on("/puerta", HTTP_POST, handleDoor);
  server.on("/ventana", HTTP_POST, handleWindow);
  server.onNotFound(handleNotFound);
  server.begin();

  Serial.println("System ready. Type help for the serial commands.");
  sendWhatsApp("System active");
}

void loop() {
  server.handleClient();
  readSensors(true);
  updateAlarmLed();
  handleSerial();
}
