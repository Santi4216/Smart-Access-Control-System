import unittest

import support

from fake_device import FakeDevice
from smart_access_control import worker
from smart_access_control.worker import StatusPoller

support.get_app()


class Recorder:
    def __init__(self, poller):
        self.statuses, self.changes = [], []
        poller.status_received.connect(self.statuses.append)
        poller.connection_changed.connect(lambda ok, msg: self.changes.append((ok, msg)))


class PollerTests(unittest.TestCase):
    def setUp(self):
        self._retry = worker.RETRY_INTERVAL_MS
        worker.RETRY_INTERVAL_MS = 50          # keep the tests fast
        self.poller = None

    def tearDown(self):
        worker.RETRY_INTERVAL_MS = self._retry
        if self.poller is not None:
            self.poller.stop()

    def start(self, device_url, timeout=0.5):
        self.poller = StatusPoller(device_url, timeout, 20, failures_before_disconnect=3)
        self.rec = Recorder(self.poller)
        self.poller.start()
        return self.poller

    def test_connects_and_reports_status(self):
        with FakeDevice() as device:
            device.state["puerta"] = "abierta"
            self.start(device.url)
            self.assertTrue(support.wait_until(lambda: len(self.rec.statuses) >= 3))
        self.assertTrue(self.rec.statuses[0]["door"])
        self.assertEqual([c[0] for c in self.rec.changes], [True])    # reported exactly once

    def test_failure_is_reported_when_the_device_was_never_reachable(self):
        self.start("http://127.0.0.1:1")
        self.assertTrue(support.wait_until(lambda: len(self.rec.changes) >= 1, 30))
        self.assertFalse(self.rec.changes[0][0])
        # Windows is slow to refuse a connection, so a timeout is also a valid failure.
        self.assertTrue(self.rec.changes[0][1].startswith(("Cannot reach", "Connection timeout")))

    def test_recovers_after_an_outage(self):
        # Regression: after 5 failures the original application never reconnected.
        device = FakeDevice().start()
        try:
            self.start(device.url)
            self.assertTrue(support.wait_until(lambda: [c[0] for c in self.rec.changes] == [True]))
            device.stop()
            self.assertTrue(support.wait_until(lambda: [c[0] for c in self.rec.changes] == [True, False], 10))
            device.start()                      # same port
            self.assertTrue(support.wait_until(lambda: [c[0] for c in self.rec.changes] == [True, False, True], 10))
        finally:
            device.stop()

    def test_isolated_http_errors_do_not_flap_the_connection(self):
        with FakeDevice() as device:
            device.fail_every = 5
            self.start(device.url)
            self.assertTrue(support.wait_until(lambda: len(device.requests) > 30, 15))
        self.assertEqual([c[0] for c in self.rec.changes], [True])

    def test_new_settings_are_used(self):
        with FakeDevice() as device:
            self.start("http://127.0.0.1:1")
            self.assertTrue(support.wait_until(lambda: len(self.rec.changes) >= 1))
            self.poller.update_settings(device.url, 0.5)
            self.assertTrue(support.wait_until(lambda: any(c[0] for c in self.rec.changes), 10))

    def test_stop_returns_quickly(self):
        import time
        with FakeDevice() as device:
            self.start(device.url)
            support.wait_until(lambda: len(self.rec.statuses) >= 1)
            started = time.monotonic()
            self.poller.stop()
            self.assertLess(time.monotonic() - started, 2.0)
            self.assertFalse(self.poller.isRunning())


if __name__ == "__main__":
    unittest.main()
