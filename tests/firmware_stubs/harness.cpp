// Test harness: compiles the real firmware sketch against the stubs and runs a script.
// The script comes from the SCRIPT environment variable: commands separated by ';'.
//   sensor <door|w1|w2> <open|closed>   change a limit switch
//   loop <n>                            run loop() n times, advancing 10 ms each
//   advance <ms>                        move the clock forward
//   serial <text>                       type a line on the serial port
//   get <path> [k=v ...]                call a GET handler
//   post <path> [k=v ...]               call a POST handler
//   notfound                            call the not-found handler
//   show <label>                        print state
#include "Arduino.h"
#include "WiFi.h"
#include "WebServer.h"
#include "ESP32Servo.h"
#include "HTTPClient.h"
#include "WiFiClientSecure.h"
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <vector>

unsigned long g_millis = 0;
int g_pin_level[64] = {0};
int g_pin_written[64] = {0};
int g_pin_mode[64] = {0};
int g_led_toggles = 0;
int g_restart_calls = 0;
SerialStub Serial;
EspStub ESP;
WiFiStub WiFi;
int g_wifi_status = WL_CONNECTED;
int g_wifi_begin_calls = 0;
int g_wifi_status_polls = 0;
std::vector<std::pair<int, int>> g_servo_writes;
std::vector<std::string> g_http_urls;

void pinMode_impl(int pin, int mode) { g_pin_mode[pin] = mode; }
void digitalWrite_impl(int pin, int value) {
  if (pin == 9 && g_pin_written[pin] != value) g_led_toggles++;
  g_pin_written[pin] = value;
}

#include FIRMWARE_INO   // the sketch under test, included as a translation unit

static std::vector<std::string> split(const std::string& text, char sep) {
  std::vector<std::string> parts;
  std::stringstream ss(text);
  std::string item;
  while (std::getline(ss, item, sep)) parts.push_back(item);
  return parts;
}

static int sensorPin(const std::string& name) {
  if (name == "door") return 16;
  if (name == "w1") return 17;
  return 18;
}

static void callHandler(const std::string& path, const std::vector<std::string>& words, int method) {
  server.args.clear();
  for (size_t i = 2; i < words.size(); i++) {
    size_t eq = words[i].find('=');
    server.args[words[i].substr(0, eq)] = words[i].substr(eq + 1);
  }
  server.lastCode = 0; server.lastType = ""; server.lastBody = ""; server.lastHeaders.clear();
  auto it = server.routes.find(path);
  if (it == server.routes.end() || it->second.first != method) {
    server.notFound();
  } else {
    it->second.second();
  }
  std::cout << "RESP code=" << server.lastCode << " type=" << server.lastType
            << " cors=" << server.lastHeaders["Access-Control-Allow-Origin"]
            << " body=" << server.lastBody << "\n";
}

int main() {
  const char* wifi = std::getenv("WIFI_OK");
  g_wifi_status = (wifi && std::string(wifi) == "0") ? WL_DISCONNECTED : WL_CONNECTED;
  const char* initial = std::getenv("INITIAL_DOOR");   // "open" starts with the door switch HIGH
  g_pin_level[16] = (initial && std::string(initial) == "open") ? HIGH : LOW;
  g_pin_level[17] = LOW;
  g_pin_level[18] = LOW;

  setup();
  std::cout << "AFTER_SETUP restarts=" << g_restart_calls << " wifi_polls=" << g_wifi_status_polls
            << " mode16=" << g_pin_mode[16] << " mode17=" << g_pin_mode[17]
            << " mode18=" << g_pin_mode[18] << " urls=" << g_http_urls.size() << "\n";
  for (const auto& u : g_http_urls) std::cout << "SETUP_URL " << u << "\n";
  g_http_urls.clear();
  g_servo_writes.clear();

  const char* script = std::getenv("SCRIPT");
  for (const auto& command : split(script ? script : "", ';')) {
    std::vector<std::string> w;
    std::stringstream ss(command);
    std::string word;
    while (ss >> word) w.push_back(word);
    if (w.empty()) continue;
    if (w[0] == "sensor") {
      g_pin_level[sensorPin(w[1])] = (w[2] == "open") ? HIGH : LOW;
    } else if (w[0] == "loop") {
      for (int i = 0; i < std::atoi(w[1].c_str()); i++) { g_millis += 10; loop(); }
    } else if (w[0] == "advance") {
      g_millis += std::strtoul(w[1].c_str(), nullptr, 10);
    } else if (w[0] == "serial") {
      std::string text;
      for (size_t i = 1; i < w.size(); i++) text += (i > 1 ? " " : "") + w[i];
      Serial.input += text + "\n";
      loop();
    } else if (w[0] == "get") {
      callHandler(w[1], w, HTTP_GET);
    } else if (w[0] == "post") {
      callHandler(w[1], w, HTTP_POST);
    } else if (w[0] == "notfound") {
      server.notFound();
      std::cout << "RESP code=" << server.lastCode << " type=" << server.lastType
                << " cors= body=" << server.lastBody << "\n";
    } else if (w[0] == "show") {
      std::cout << "SHOW " << w[1] << " led=" << g_pin_written[9] << " toggles=" << g_led_toggles << "\n";
    }
  }

  for (const auto& sw : g_servo_writes) std::cout << "SERVO pin=" << sw.first << " angle=" << sw.second << "\n";
  for (const auto& u : g_http_urls) std::cout << "URL " << u << "\n";
  std::cout << "RESTARTS=" << g_restart_calls << "\n";
  std::string log = Serial.log;
  for (char& c : log) if (c == '\n') c = '|';
  std::cout << "SERIAL=" << log << "\n";
  return 0;
}
