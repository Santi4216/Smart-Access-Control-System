import unittest

import support  # noqa: F401

from fake_device import FakeDevice
from smart_access_control.client import ConnectionTracker, DeviceClient, DeviceError


class ClientTests(unittest.TestCase):
    def test_get_status(self):
        with FakeDevice() as device:
            device.state["puerta"] = "abierta"
            status = DeviceClient(device.url, 1).get_status()
        self.assertEqual(status, {"door": True, "window1": False, "window2": False})

    def test_unreachable(self):
        with self.assertRaises(DeviceError) as ctx:
            DeviceClient("http://127.0.0.1:1", 1).get_status()
        # Windows takes about 2 s to refuse a connection, which can exceed the 1 s timeout.
        self.assertIn(str(ctx.exception), ("Cannot reach http://127.0.0.1:1", "Connection timeout"))

    def test_timeout(self):
        with FakeDevice() as device:
            device.delay = 1.0
            with self.assertRaises(DeviceError) as ctx:
                DeviceClient(device.url, 0.2).get_status()
        self.assertEqual(str(ctx.exception), "Connection timeout")

    def test_http_error_is_a_failure(self):
        # Regression: a non-200 answer used to be ignored silently.
        with FakeDevice() as device:
            device.status_code = 503
            with self.assertRaises(DeviceError) as ctx:
                DeviceClient(device.url, 1).get_status()
        self.assertEqual(str(ctx.exception), "HTTP error 503")

    def test_invalid_json(self):
        with FakeDevice() as device:
            device.raw_body = "not json"
            with self.assertRaises(DeviceError) as ctx:
                DeviceClient(device.url, 1).get_status()
        self.assertTrue(str(ctx.exception).startswith("Invalid response"))

    def test_json_that_is_not_an_object(self):
        with FakeDevice() as device:
            device.raw_body = "[1, 2]"
            with self.assertRaises(DeviceError):
                DeviceClient(device.url, 1).get_status()

    def test_commands_reach_the_device(self):
        with FakeDevice() as device:
            client = DeviceClient(device.url, 1)
            client.send_command("door", True)
            client.send_command("window2", True)
            self.assertEqual(device.state["puerta"], "abierta")
            self.assertEqual(device.state["ventana2"], "abierta")
            client.send_command("door", False)
            self.assertEqual(device.state["puerta"], "cerrada")
            self.assertIn(("POST", "/ventana", {"numero": "2", "accion": "abrir"}), device.requests)

    def test_command_failure(self):
        with FakeDevice() as device:
            device.status_code = 500
            with self.assertRaises(DeviceError):
                DeviceClient(device.url, 1).send_command("door", True)

    def test_trailing_slash_in_the_address(self):
        with FakeDevice() as device:
            self.assertIn("door", DeviceClient(device.url + "/", 1).get_status())


class TrackerTests(unittest.TestCase):
    def test_default_needs_three_consecutive_failures(self):
        tracker = ConnectionTracker()
        tracker.on_success()
        self.assertFalse(tracker.on_failure())
        self.assertFalse(tracker.on_failure())
        self.assertTrue(tracker.on_failure())

    def test_connection_is_reported_once(self):
        tracker = ConnectionTracker(3)
        self.assertTrue(tracker.on_success())
        self.assertFalse(tracker.on_success())

    def test_isolated_failures_do_not_disconnect(self):
        tracker = ConnectionTracker(3)
        tracker.on_success()
        for _ in range(20):
            self.assertFalse(tracker.on_failure())
            self.assertFalse(tracker.on_failure())
            tracker.on_success()
        self.assertTrue(tracker.connected)

    def test_consecutive_failures_disconnect_once(self):
        tracker = ConnectionTracker(3)
        tracker.on_success()
        results = [tracker.on_failure() for _ in range(6)]
        self.assertEqual(results, [False, False, True, False, False, False])
        self.assertFalse(tracker.connected)

    def test_failure_is_reported_even_if_never_connected(self):
        tracker = ConnectionTracker(3)
        self.assertEqual([tracker.on_failure() for _ in range(4)], [False, False, True, False])

    def test_recovery_is_reported(self):
        tracker = ConnectionTracker(2)
        tracker.on_success()
        tracker.on_failure()
        tracker.on_failure()
        self.assertTrue(tracker.on_success())


if __name__ == "__main__":
    unittest.main()
