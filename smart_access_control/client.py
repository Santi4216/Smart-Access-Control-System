"""HTTP client and connection tracking. No Qt code here, so it is easy to test."""
import threading
from typing import Dict, Optional

import requests

from .protocol import STATUS_PATH, command_request, parse_status


class DeviceError(Exception):
    """A request to the device failed. The message is meant for the user."""


class DeviceClient:
    """Talks to the ESP32 over HTTP. Safe to use from several threads."""

    def __init__(self, base_url: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._local = threading.local()   # one requests.Session per thread

    def _session(self) -> requests.Session:
        session = getattr(self._local, "session", None)
        if session is None:
            session = self._local.session = requests.Session()
        return session

    def _request(self, method: str, path: str, params=None) -> requests.Response:
        url = self.base_url + path
        try:
            response = self._session().request(method, url, params=params, timeout=self.timeout)
            response.raise_for_status()
            return response
        except requests.exceptions.Timeout:
            raise DeviceError("Connection timeout") from None
        except requests.exceptions.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "?"
            raise DeviceError(f"HTTP error {code}") from None
        except requests.exceptions.RequestException:
            raise DeviceError(f"Cannot reach {self.base_url}") from None

    def get_status(self) -> Dict[str, Optional[bool]]:
        """Return ``{device: True/False/None}`` (open, closed, unknown)."""
        response = self._request("GET", STATUS_PATH)
        try:
            payload = response.json()
            return parse_status(payload)
        except ValueError as exc:
            raise DeviceError(f"Invalid response: {exc}") from None

    def send_command(self, device: str, open_device: bool) -> None:
        """Open or close a device. Raises DeviceError if the device does not accept it."""
        path, params = command_request(device, open_device)
        self._request("POST", path, params=params)


class ConnectionTracker:
    """Decides when the connection is reported as lost or restored.

    A single failed request does not change the state; ``failures_before_disconnect``
    consecutive failures do. Any success resets the counter. A change is reported once.
    """

    def __init__(self, failures_before_disconnect: int = 3) -> None:
        self.failures_before_disconnect = failures_before_disconnect
        self.connected = False
        self.failures = 0
        self._failure_reported = False

    def on_success(self) -> bool:
        """Register a successful request. True when the connection was just established."""
        self.failures = 0
        self._failure_reported = False
        if not self.connected:
            self.connected = True
            return True
        return False

    def on_failure(self) -> bool:
        """Register a failed request. True when the failure should be reported now."""
        self.failures += 1
        if self.failures < self.failures_before_disconnect:
            return False
        if self.connected or not self._failure_reported:
            self.connected = False
            self._failure_reported = True
            return True
        return False
