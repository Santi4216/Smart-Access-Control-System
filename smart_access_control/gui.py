"""Main window of the desktop application."""
import sys
import time
from datetime import datetime
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from . import __version__
from .client import DeviceClient
from .config import Config, normalize_url, validate_timeout
from .theme import PALETTES, build_stylesheet, state_style
from .worker import CommandThread, StatusPoller

DEVICE_LABELS = {"door": "Door", "window1": "Window 1", "window2": "Window 2"}
STATE_TEXT = {True: "Open", False: "Closed", None: "Unknown"}
STATE_KIND = {True: "open", False: "closed", None: "unknown"}
LED_COLORS = {True: ("#27ae60", "#2ecc71"), False: ("#e74c3c", "#e74c3c")}


class SettingsDialog(QDialog):
    """Edit the device address and the request timeout."""

    def __init__(self, parent: QWidget, config: Config) -> None:
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("Settings")
        self.setModal(True)
        layout = QFormLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.url_input = QLineEdit(config["device_url"])
        self.timeout_input = QLineEdit(f"{config['timeout']:g}")
        layout.addRow(QLabel("Device address:"), self.url_input)
        layout.addRow(QLabel("Timeout (seconds):"), self.timeout_input)
        buttons = QHBoxLayout()
        save = QPushButton("Save")
        save.clicked.connect(self.save)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        layout.addRow(buttons)
        self.setLayout(layout)
        self.resize(420, 200)

    def save(self) -> None:
        try:
            url = normalize_url(self.url_input.text())
            timeout = validate_timeout(self.timeout_input.text())
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid value", str(exc))
            return
        self.config.set("device_url", url)
        self.config.set("timeout", timeout)
        self.accept()


class MainWindow(QWidget):
    """Shows the state of the door and windows and sends open/close commands."""

    def __init__(self, config: Optional[Config] = None, start_polling: bool = True) -> None:
        super().__init__()
        self.config = config if config is not None else Config()
        self.theme = self.config["theme"]
        self.states: Dict[str, Optional[bool]] = {name: None for name in DEVICE_LABELS}
        self.connected = False
        self._connected_since: Optional[float] = None
        self._led_on = False
        self._commands: List[CommandThread] = []
        self._pending = set()

        self._build_ui()
        self.apply_theme()

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._blink_led)
        self._blink_timer.start(500)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_connection_time)
        self._clock_timer.start(1000)

        self.poller = StatusPoller(self.config["device_url"], self.config["timeout"],
                                   self.config["update_interval"])
        self.poller.status_received.connect(self.on_status)
        self.poller.connection_changed.connect(self.on_connection_changed)
        if start_polling:
            self.poller.start()

    # ---- construction -------------------------------------------------------------

    def _build_ui(self) -> None:
        self.setWindowTitle("Smart Access Control System")
        self.resize(900, 760)
        root = QVBoxLayout()
        root.setSpacing(15)
        root.setContentsMargins(20, 20, 20, 20)

        header = QHBoxLayout()
        title = QLabel("Smart Access Control System")
        title.setStyleSheet("font-size: 18px; font-weight: 700; padding: 10px;")
        header.addWidget(title)
        header.addStretch()
        self.theme_button = QPushButton()
        self.theme_button.setMaximumWidth(150)
        self.theme_button.clicked.connect(self.toggle_theme)
        header.addWidget(self.theme_button)
        self.settings_button = QPushButton("Settings")
        self.settings_button.setMaximumWidth(120)
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.settings_button)
        root.addLayout(header)

        status_group = QGroupBox("System status")
        status_layout = QVBoxLayout()
        row = QHBoxLayout()
        self.led_label = QLabel("●")
        row.addWidget(self.led_label)
        self.status_label = QLabel("Connecting...")
        self.status_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        row.addWidget(self.status_label, 1)
        status_layout.addLayout(row)
        times = QHBoxLayout()
        self.connection_time_label = QLabel("Connected for: --:--:--")
        self.last_update_label = QLabel("Last update: --:--:--")
        times.addWidget(self.connection_time_label)
        times.addWidget(self.last_update_label)
        status_layout.addLayout(times)
        status_group.setLayout(status_layout)
        root.addWidget(status_group)

        devices_group = QGroupBox("Devices")
        grid = QGridLayout()
        grid.setSpacing(20)
        self.state_labels: Dict[str, QLabel] = {}
        self.buttons: Dict[str, QPushButton] = {}
        for column, (name, label) in enumerate(DEVICE_LABELS.items()):
            state_label = QLabel()
            state_label.setAlignment(Qt.AlignCenter)
            button = QPushButton()
            button.clicked.connect(lambda _checked=False, n=name: self.toggle_device(n))
            grid.addWidget(state_label, 0, column)
            grid.addWidget(button, 1, column)
            self.state_labels[name] = state_label
            self.buttons[name] = button
        devices_group.setLayout(grid)
        root.addWidget(devices_group)

        security_group = QGroupBox("Security")
        security_layout = QVBoxLayout()
        self.alarm_label = QLabel()
        self.alarm_label.setAlignment(Qt.AlignCenter)
        security_layout.addWidget(self.alarm_label)
        security_group.setLayout(security_layout)
        root.addWidget(security_group)

        footer = QLabel(f"Smart Access Control System | v{__version__} | © 2026 David Santiago García Suárez")
        footer.setAlignment(Qt.AlignCenter)
        self.footer_label = footer
        root.addWidget(footer)
        self.setLayout(root)
        self._refresh_devices()

    # ---- theme --------------------------------------------------------------------

    def apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(self.theme))
        self.theme_button.setText("Dark theme" if self.theme == "light" else "Light theme")
        palette = PALETTES[self.theme]
        self.status_label.setStyleSheet(
            f"font-size: 13px; padding: 8px 12px; background-color: {palette['status_bg']};"
            f" border: 1px solid {palette['status_border']}; border-radius: 6px; font-weight: 500;")
        small = f"font-size: 12px; color: {palette['muted']};"
        self.connection_time_label.setStyleSheet(small)
        self.last_update_label.setStyleSheet(small)
        self.footer_label.setStyleSheet(f"color: {palette['muted']}; font-size: 11px; padding: 8px;")
        self._blink_led()
        self._refresh_devices()

    def toggle_theme(self) -> None:
        self.theme = "dark" if self.theme == "light" else "light"
        self.config.set("theme", self.theme)
        self.apply_theme()

    # ---- state display -----------------------------------------------------------

    def _refresh_devices(self) -> None:
        for name, label in DEVICE_LABELS.items():
            state = self.states[name]
            self.state_labels[name].setText(f"{label}: {STATE_TEXT[state]}")
            self.state_labels[name].setStyleSheet(state_style(self.theme, STATE_KIND[state], 12))
            button = self.buttons[name]
            if state is None:
                button.setText(f"{label}")
            else:
                button.setText(f"{'Close' if state else 'Open'} {label.lower()}")
            button.setEnabled(self.connected and state is not None and name not in self._pending)
        self._refresh_alarm()

    def _refresh_alarm(self) -> None:
        door = self.states["door"]
        if door is True:
            text, kind = "ALERT - Door open", "open"
        elif door is False:
            text, kind = "Normal - Door closed", "closed"
        else:
            text, kind = "No data - Door state unknown", "unknown"
        self.alarm_label.setText(text)
        self.alarm_label.setStyleSheet(state_style(self.theme, kind, 14))

    def _blink_led(self) -> None:
        if self.connected:
            self._led_on = not self._led_on
            color = LED_COLORS[True][0 if self._led_on else 1]
        else:
            color = LED_COLORS[False][0]
        self.led_label.setStyleSheet(f"font-size: 20px; color: {color}; padding: 5px;")

    def _update_connection_time(self) -> None:
        if self.connected and self._connected_since is not None:
            elapsed = int(time.monotonic() - self._connected_since)
            self.connection_time_label.setText(
                f"Connected for: {elapsed // 3600:02d}:{(elapsed % 3600) // 60:02d}:{elapsed % 60:02d}")
        else:
            self.connection_time_label.setText("Connected for: --:--:--")

    # ---- events from the poller --------------------------------------------------

    def on_status(self, status: dict) -> None:
        self.states.update(status)
        self.last_update_label.setText(f"Last update: {datetime.now().strftime('%H:%M:%S')}")
        self._refresh_devices()

    def on_connection_changed(self, connected: bool, message: str) -> None:
        self.connected = connected
        if connected:
            self._connected_since = time.monotonic()
            self.status_label.setText("Connected to the ESP32")
        else:
            self._connected_since = None
            # The last known state may be stale: show it as unknown.
            self.states = {name: None for name in DEVICE_LABELS}
            self.status_label.setText(f"No connection: {message}")
        self._update_connection_time()
        self._blink_led()
        self._refresh_devices()

    # ---- commands ----------------------------------------------------------------

    def toggle_device(self, device: str) -> None:
        state = self.states[device]
        if state is None or not self.connected or device in self._pending:
            return
        self._pending.add(device)
        self.status_label.setText(f"Sending command to {DEVICE_LABELS[device].lower()}...")
        thread = CommandThread(DeviceClient(self.config["device_url"], self.config["timeout"]),
                               device, not state)
        thread.succeeded.connect(self._on_command_succeeded)
        thread.failed.connect(self._on_command_failed)
        thread.finished.connect(lambda t=thread: self._forget_command(t))
        self._commands.append(thread)
        self._refresh_devices()
        thread.start()

    def _forget_command(self, thread: CommandThread) -> None:
        if thread in self._commands:
            self._commands.remove(thread)
        thread.deleteLater()

    def _on_command_succeeded(self, device: str, opened: bool) -> None:
        self._pending.discard(device)
        self.status_label.setText(f"Command accepted: {'open' if opened else 'close'} {DEVICE_LABELS[device].lower()}")
        # The displayed state comes from the device, not from the command.
        self.poller.refresh_now()
        self._refresh_devices()

    def _on_command_failed(self, device: str, message: str) -> None:
        self._pending.discard(device)
        self.status_label.setText(f"Command failed: {message}")
        self._refresh_devices()

    # ---- settings and shutdown ---------------------------------------------------

    def open_settings(self) -> None:
        if SettingsDialog(self, self.config).exec_():
            self.poller.update_settings(self.config["device_url"], self.config["timeout"])

    def closeEvent(self, event) -> None:
        self.poller.stop()
        for thread in list(self._commands):
            thread.wait(3000)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow()
    window.show()
    return app.exec_()
