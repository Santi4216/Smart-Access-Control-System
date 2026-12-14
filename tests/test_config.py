import json
import os
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401

from smart_access_control import config as cfg
from smart_access_control.config import Config, normalize_url, validate_timeout


class NormalizeUrlTests(unittest.TestCase):
    def test_adds_scheme_and_strips_slash(self):
        self.assertEqual(normalize_url("192.168.1.5"), "http://192.168.1.5")
        self.assertEqual(normalize_url(" http://10.0.0.2:8080/ "), "http://10.0.0.2:8080")

    def test_rejects_bad_values(self):
        for bad in ("", "   ", "ftp://host", "http://", "http://host:99999", "http://host:abc"):
            with self.assertRaises(ValueError, msg=bad):
                normalize_url(bad)


class TimeoutTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_timeout("2.5"), 2.5)

    def test_invalid(self):
        for bad in ("abc", "0", "31", None):
            with self.assertRaises(ValueError, msg=str(bad)):
                validate_timeout(bad)


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "sub" / "config.json"

    def tearDown(self):
        self.dir.cleanup()

    def test_defaults_when_no_file(self):
        self.assertEqual(Config(self.path).values, cfg.DEFAULTS)

    def test_default_path_is_outside_the_source_tree(self):
        self.assertTrue(str(cfg.default_config_path()).startswith(str(Path.home())))

    def test_set_saves_and_reloads(self):
        config = Config(self.path)
        config.set("theme", "dark")
        config.set("device_url", "10.1.1.1")
        again = Config(self.path)
        self.assertEqual(again["theme"], "dark")
        self.assertEqual(again["device_url"], "http://10.1.1.1")

    def test_set_rejects_invalid_values_and_keeps_the_old_one(self):
        config = Config(self.path)
        with self.assertRaises(ValueError):
            config.set("theme", "neon")
        self.assertEqual(config["theme"], "light")

    def test_invalid_stored_values_fall_back_per_key(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"theme": "neon", "timeout": 5, "device_url": ""}))
        config = Config(self.path)
        self.assertEqual(config["theme"], "light")
        self.assertEqual(config["timeout"], 5.0)
        self.assertEqual(config["device_url"], cfg.DEFAULTS["device_url"])

    def test_corrupt_file_gives_defaults(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json")
        self.assertEqual(Config(self.path).values, cfg.DEFAULTS)

    def test_save_leaves_no_temporary_files(self):
        Config(self.path).set("theme", "dark")
        self.assertEqual(os.listdir(self.path.parent), ["config.json"])

    def test_unwritable_location_does_not_raise(self):
        blocker = Path(self.dir.name) / "file"
        blocker.write_text("x")
        config = Config(blocker / "config.json")      # parent is a file
        self.assertFalse(config.save())


if __name__ == "__main__":
    unittest.main()
