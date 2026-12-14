#pragma once
#include "Arduino.h"
#include <map>
#include <string>

#define HTTP_GET 1
#define HTTP_POST 3

typedef void (*THandlerFunction)();

class WebServer {
 public:
  std::map<std::string, std::pair<int, THandlerFunction>> routes;   // path -> (method, handler)
  THandlerFunction notFound = nullptr;
  std::map<std::string, std::string> args;      // request arguments (set by the harness)
  int lastCode = 0;
  std::string lastType, lastBody;
  std::map<std::string, std::string> lastHeaders;
  WebServer(int) {}
  void on(const char* path, int method, THandlerFunction h) { routes[path] = {method, h}; }
  void onNotFound(THandlerFunction h) { notFound = h; }
  void begin() {}
  void handleClient() {}
  bool hasArg(const char* name) { return args.count(name) > 0; }
  String arg(const char* name) { return args.count(name) ? String(args[name]) : String(); }
  void sendHeader(const char* k, const char* v) { lastHeaders[k] = v; }
  void send(int code, const char* type, const String& body) {
    lastCode = code; lastType = type; lastBody = body.s;
  }
};
