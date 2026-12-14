#pragma once
#include "Arduino.h"
#include "WiFiClientSecure.h"
#include <vector>

extern std::vector<std::string> g_http_urls;   // every URL requested with GET

class HTTPClient {
 public:
  std::string url;
  void setTimeout(unsigned long) {}
  bool begin(WiFiClientSecure&, const String& u) { url = u.s; return true; }
  int GET() { g_http_urls.push_back(url); return 200; }
  void end() {}
};
