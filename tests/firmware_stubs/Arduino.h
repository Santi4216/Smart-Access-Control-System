// Minimal Arduino/ESP32 core stub used to compile the firmware on a PC (tests only).
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <algorithm>
#include <cctype>

#define INPUT_PULLUP 0x05
#define OUTPUT 0x03
#define HIGH 1
#define LOW 0

extern unsigned long g_millis;
extern int g_pin_level[64];       // what digitalRead() returns (set by the harness)
extern int g_pin_written[64];     // last value written with digitalWrite()
extern int g_pin_mode[64];
extern int g_led_toggles;         // number of digitalWrite changes on the LED pin
extern int g_restart_calls;

inline unsigned long millis() { return g_millis; }
inline void delay(unsigned long ms) { g_millis += ms; }
void pinMode_impl(int pin, int mode);
inline void pinMode(int pin, int mode) { pinMode_impl(pin, mode); }
inline int digitalRead(int pin) { return g_pin_level[pin]; }
void digitalWrite_impl(int pin, int value);
inline void digitalWrite(int pin, int value) { digitalWrite_impl(pin, value); }

class String {
 public:
  std::string s;
  String() {}
  String(const char* c) : s(c) {}
  String(const std::string& c) : s(c) {}
  String(int v) : s(std::to_string(v)) {}
  String(unsigned long v) : s(std::to_string(v)) {}
  String& operator+=(const String& o) { s += o.s; return *this; }
  String& operator+=(const char* o) { s += o; return *this; }
  String& operator+=(char c) { s += c; return *this; }
  const char* c_str() const { return s.c_str(); }
  unsigned int length() const { return (unsigned int)s.size(); }
  void trim() {
    size_t a = s.find_first_not_of(" \t\r\n");
    size_t b = s.find_last_not_of(" \t\r\n");
    s = (a == std::string::npos) ? "" : s.substr(a, b - a + 1);
  }
  void toLowerCase() { for (auto& c : s) c = (char)std::tolower((unsigned char)c); }
  bool operator==(const char* o) const { return s == o; }
  bool operator!=(const char* o) const { return s != o; }
};
inline String operator+(const String& a, const String& b) { return String(a.s + b.s); }
inline String operator+(const String& a, const char* b) { return String(a.s + b); }
inline String operator+(const char* a, const String& b) { return String(std::string(a) + b.s); }

class IPAddress {
 public:
  String toString() const { return String("192.168.1.50"); }
};

class SerialStub {
 public:
  std::string log;
  std::string input;      // text waiting to be read
  void begin(long) {}
  int available() { return input.empty() ? 0 : 1; }
  String readStringUntil(char terminator) {
    size_t pos = input.find(terminator);
    std::string line = input.substr(0, pos);
    input.erase(0, pos == std::string::npos ? input.size() : pos + 1);
    return String(line);
  }
  void print(const char* v) { log += v; }
  void print(const String& v) { log += v.s; }
  void print(const IPAddress& v) { log += v.toString().s; }
  void print(int v) { log += std::to_string(v); }
  void println() { log += "\n"; }
  void println(const char* v) { print(v); log += "\n"; }
  void println(const String& v) { print(v); log += "\n"; }
  void println(const IPAddress& v) { print(v); log += "\n"; }
  void println(int v) { print(v); log += "\n"; }
};
extern SerialStub Serial;

class EspStub {
 public:
  void restart() { g_restart_calls++; }
};
extern EspStub ESP;
