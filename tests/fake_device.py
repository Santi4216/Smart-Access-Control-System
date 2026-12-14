"""A fake ESP32 access controller (HTTP server on localhost) for the tests."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


class _Server(HTTPServer):
    allow_reuse_address = True

    def handle_error(self, request, client_address):   # ignore broken pipes on timeouts
        pass


class FakeDevice:
    def __init__(self):
        self.state = {"puerta": "cerrada", "ventana1": "cerrada", "ventana2": "cerrada"}
        self.raw_body = None          # send this text instead of the JSON status
        self.status_code = 200
        self.delay = 0.0
        self.fail_every = 0           # every N-th request answers HTTP 500
        self.requests = []            # (method, path, query)
        self.port = 0
        self._server = None
        self._thread = None
        self._count = 0
        self._lock = threading.Lock()

    def _handler(device):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _answer(self, code, body, content_type="application/json"):
                data = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _handle(self, method):
                parsed = urlparse(self.path)
                query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                with device._lock:
                    device._count += 1
                    device.requests.append((method, parsed.path, query))
                    count = device._count
                if device.delay:
                    import time
                    time.sleep(device.delay)
                if device.fail_every and count % device.fail_every == 0:
                    return self._answer(500, "boom", "text/plain")
                if device.status_code != 200:
                    return self._answer(device.status_code, "error", "text/plain")
                if method == "GET" and parsed.path == "/estado":
                    body = device.raw_body if device.raw_body is not None else json.dumps(device.state)
                    return self._answer(200, body)
                if method == "POST" and parsed.path == "/puerta":
                    if query.get("accion") not in ("abrir", "cerrar"):
                        return self._answer(400, "bad", "text/plain")
                    device.state["puerta"] = "abierta" if query["accion"] == "abrir" else "cerrada"
                    return self._answer(200, "OK", "text/plain")
                if method == "POST" and parsed.path == "/ventana":
                    if query.get("numero") not in ("1", "2") or query.get("accion") not in ("abrir", "cerrar"):
                        return self._answer(400, "bad", "text/plain")
                    key = "ventana" + query["numero"]
                    device.state[key] = "abierta" if query["accion"] == "abrir" else "cerrada"
                    return self._answer(200, "OK", "text/plain")
                return self._answer(404, "not found", "text/plain")

            def do_GET(self):
                self._handle("GET")

            def do_POST(self):
                self._handle("POST")
        return Handler

    def start(self):
        self._server = _Server(("127.0.0.1", self.port), self._handler())
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
