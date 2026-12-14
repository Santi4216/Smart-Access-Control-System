import unittest

import support  # noqa: F401

from smart_access_control.protocol import command_request, parse_status


class ParseStatusTests(unittest.TestCase):
    def test_open_and_closed(self):
        result = parse_status({"puerta": "abierta", "ventana1": "cerrada", "ventana2": "abierta"})
        self.assertEqual(result, {"door": True, "window1": False, "window2": True})

    def test_missing_key_is_unknown_not_closed(self):
        # Regression: a missing key used to be shown as "closed".
        result = parse_status({"puerta": "abierta"})
        self.assertIsNone(result["window1"])
        self.assertIsNone(result["window2"])

    def test_unrecognised_value_is_unknown(self):
        self.assertIsNone(parse_status({"puerta": "quizas"})["door"])

    def test_extra_keys_are_ignored(self):
        result = parse_status({"puerta": "cerrada", "ip": "10.0.0.1", "wifi_rssi": -50})
        self.assertFalse(result["door"])

    def test_non_object_is_rejected(self):
        for bad in (None, [], "text", 5):
            with self.assertRaises(ValueError):
                parse_status(bad)


class CommandRequestTests(unittest.TestCase):
    def test_door(self):
        self.assertEqual(command_request("door", True), ("/puerta", {"accion": "abrir"}))
        self.assertEqual(command_request("door", False), ("/puerta", {"accion": "cerrar"}))

    def test_windows(self):
        self.assertEqual(command_request("window1", True), ("/ventana", {"numero": "1", "accion": "abrir"}))
        self.assertEqual(command_request("window2", False), ("/ventana", {"numero": "2", "accion": "cerrar"}))

    def test_unknown_device(self):
        with self.assertRaises(ValueError):
            command_request("garage", True)


if __name__ == "__main__":
    unittest.main()
