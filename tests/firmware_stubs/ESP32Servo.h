#pragma once
#include "Arduino.h"
#include <vector>

extern std::vector<std::pair<int, int>> g_servo_writes;   // (pin, angle) in call order

class Servo {
 public:
  int pin = -1;
  void attach(int p, int, int) { pin = p; }
  void write(int angle) { g_servo_writes.push_back({pin, angle}); }
};

class ESP32PWM {
 public:
  static void allocateTimer(int) {}
};
