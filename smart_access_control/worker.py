"""Background threads, so the window never freezes while the network is slow."""
import threading
from typing import Optional

from PyQt5.QtCore import QThread, pyqtSignal

from .client import ConnectionTracker, DeviceClient, DeviceError

RETRY_INTERVAL_MS = 2000   # polling period while the device is not answering


class StatusPoller(QThread):
    """Polls the device status. It never stops retrying after a failure."""

    status_received = pyqtSignal(dict)           # {device: True/False/None}
    connection_changed = pyqtSignal(bool, str)   # connected, message

    def __init__(self, url: str, timeout: float, interval_ms: int,
                 failures_before_disconnect: int = 3) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._client = DeviceClient(url, timeout)
        self.interval_ms = interval_ms
        self.tracker = ConnectionTracker(failures_before_disconnect)
        self._running = False
        self._wake = threading.Event()

    def update_settings(self, url: str, timeout: float) -> None:
        """Use a new address and timeout from the next request on."""
        with self._lock:
            self._client = DeviceClient(url, timeout)
        self._wake.set()

    def refresh_now(self) -> None:
        """Ask for a status request right away."""
        self._wake.set()

    def stop(self) -> None:
        self._running = False
        self._wake.set()
        self.wait(5000)

    def _wait_time(self) -> float:
        healthy = self.tracker.connected and self.tracker.failures == 0
        interval = self.interval_ms if healthy else max(self.interval_ms, RETRY_INTERVAL_MS)
        return interval / 1000.0

    def run(self) -> None:
        self._running = True
        while self._running:
            with self._lock:
                client = self._client
            try:
                status = client.get_status()
            except DeviceError as exc:
                if self.tracker.on_failure():
                    self.connection_changed.emit(False, str(exc))
            else:
                restored = self.tracker.on_success()
                self.status_received.emit(status)
                if restored:
                    self.connection_changed.emit(True, "Connected")
            self._wake.wait(self._wait_time())
            self._wake.clear()


class CommandThread(QThread):
    """Sends one open/close command without blocking the window."""

    succeeded = pyqtSignal(str, bool)   # device, True if it was an "open" command
    failed = pyqtSignal(str, str)       # device, message

    def __init__(self, client: DeviceClient, device: str, open_device: bool) -> None:
        super().__init__()
        self._client = client
        self.device = device
        self.open_device = open_device

    def run(self) -> None:
        try:
            self._client.send_command(self.device, self.open_device)
        except DeviceError as exc:
            self.failed.emit(self.device, str(exc))
        else:
            self.succeeded.emit(self.device, self.open_device)
