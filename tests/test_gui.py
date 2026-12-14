import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support

from fake_device import FakeDevice
from smart_access_control.config import Config
from smart_access_control.gui import MainWindow, SettingsDialog

support.get_app()


class WindowTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.config = Config(Path(self.dir.name) / "config.json")
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.close()
        self.dir.cleanup()

    def make(self, start_polling=False):
        window = MainWindow(self.config, start_polling=start_polling)
        self.windows.append(window)
        return window


class DisplayTests(WindowTestCase):
    def test_starts_with_unknown_states_and_disabled_buttons(self):
        window = self.make()
        for name in window.states:
            self.assertIn("Unknown", window.state_labels[name].text())
            self.assertFalse(window.buttons[name].isEnabled())
        self.assertIn("No data", window.alarm_label.text())

    def test_status_updates_labels_and_buttons(self):
        window = self.make()
        window.on_connection_changed(True, "Connected")
        window.on_status({"door": True, "window1": False, "window2": None})
        self.assertIn("Open", window.state_labels["door"].text())
        self.assertIn("Closed", window.state_labels["window1"].text())
        self.assertIn("Unknown", window.state_labels["window2"].text())
        self.assertEqual(window.buttons["door"].text(), "Close door")
        self.assertEqual(window.buttons["window1"].text(), "Open window 1")
        self.assertTrue(window.buttons["door"].isEnabled())
        self.assertFalse(window.buttons["window2"].isEnabled())    # unknown: no safe action

    def test_alarm_follows_the_door(self):
        window = self.make()
        window.on_connection_changed(True, "Connected")
        window.on_status({"door": True, "window1": False, "window2": False})
        self.assertIn("ALERT", window.alarm_label.text())
        window.on_status({"door": False, "window1": False, "window2": False})
        self.assertIn("Normal", window.alarm_label.text())

    def test_connection_loss_makes_everything_unknown(self):
        # Regression: stale values stayed on screen after the connection was lost.
        window = self.make()
        window.on_connection_changed(True, "Connected")
        window.on_status({"door": True, "window1": True, "window2": False})
        window.on_connection_changed(False, "Cannot reach http://x")
        for name in window.states:
            self.assertIn("Unknown", window.state_labels[name].text())
            self.assertFalse(window.buttons[name].isEnabled())
        self.assertIn("No data", window.alarm_label.text())
        self.assertIn("Cannot reach", window.status_label.text())
        self.assertIn("--", window.connection_time_label.text())

    def test_theme_toggle_is_saved(self):
        window = self.make()
        window.toggle_theme()
        self.assertEqual(window.theme, "dark")
        self.assertEqual(Config(self.config.path)["theme"], "dark")
        self.assertEqual(window.theme_button.text(), "Light theme")


class CommandTests(WindowTestCase):
    def connect_to(self, device):
        self.config.set("device_url", device.url)
        self.config.set("timeout", 1)
        window = self.make(start_polling=True)
        self.assertTrue(support.wait_until(lambda: window.connected and window.states["door"] is not None))
        return window

    def test_open_the_door_through_the_device(self):
        with FakeDevice() as device:
            window = self.connect_to(device)
            window.toggle_device("door")
            self.assertTrue(support.wait_until(lambda: window.states["door"] is True))
            self.assertEqual(device.state["puerta"], "abierta")
            self.assertIn("ALERT", window.alarm_label.text())
            window.toggle_device("door")
            self.assertTrue(support.wait_until(lambda: window.states["door"] is False))

    def test_failed_command_does_not_change_the_displayed_state(self):
        # Regression: the original flipped the state before knowing the result.
        with FakeDevice() as device:
            window = self.connect_to(device)
            device.status_code = 500
            window.toggle_device("window1")
            self.assertTrue(support.wait_until(lambda: "Command failed" in window.status_label.text()))
            self.assertFalse(window.states["window1"])
            self.assertEqual(device.state["ventana1"], "cerrada")
            self.assertTrue(window.buttons["window1"].isEnabled())

    def test_button_is_disabled_while_a_command_is_pending(self):
        with FakeDevice() as device:
            window = self.connect_to(device)
            device.delay = 0.5
            window.toggle_device("window2")
            self.assertFalse(window.buttons["window2"].isEnabled())
            window.toggle_device("window2")        # ignored: already pending
            self.assertTrue(support.wait_until(lambda: window.buttons["window2"].isEnabled(), 5))
            posts = [r for r in device.requests if r[0] == "POST"]
            self.assertEqual(len(posts), 1)

    def test_commands_are_ignored_without_a_known_state(self):
        window = self.make()
        window.toggle_device("door")
        self.assertEqual(len(window._commands), 0)


class ResponsivenessTests(WindowTestCase):
    def test_slow_device_does_not_freeze_the_window(self):
        # Regression: HTTP requests ran in the GUI thread.
        import time
        with FakeDevice() as device:
            device.delay = 0.8
            self.config.set("device_url", device.url)
            self.config.set("timeout", 3)
            window = self.make(start_polling=True)
            app = support.get_app()
            longest, last, end = 0.0, time.monotonic(), time.monotonic() + 2.0
            while time.monotonic() < end:
                app.processEvents()
                now = time.monotonic()
                longest = max(longest, now - last)
                last = now
                time.sleep(0.005)
        self.assertLess(longest, 0.3)


class SettingsTests(WindowTestCase):
    def test_valid_settings_are_saved(self):
        dialog = SettingsDialog(self.make(), self.config)
        dialog.url_input.setText("10.0.0.7")
        dialog.timeout_input.setText("4")
        dialog.save()
        self.assertEqual(self.config["device_url"], "http://10.0.0.7")
        self.assertEqual(self.config["timeout"], 4.0)

    def test_invalid_settings_are_rejected(self):
        before = dict(self.config.values)
        dialog = SettingsDialog(self.make(), self.config)
        dialog.timeout_input.setText("100")
        with mock.patch("smart_access_control.gui.QMessageBox.warning") as warning:
            dialog.save()
        warning.assert_called_once()
        self.assertEqual(self.config.values, before)


if __name__ == "__main__":
    unittest.main()
