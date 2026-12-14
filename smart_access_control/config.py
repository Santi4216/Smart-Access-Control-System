"""User settings stored in a small JSON file, with validation."""
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

DEFAULTS: Dict[str, Any] = {
    "device_url": "http://192.168.137.209",
    "timeout": 2.0,            # seconds, per HTTP request
    "update_interval": 1000,   # milliseconds between status requests
    "theme": "light",          # "light" or "dark"
}
TIMEOUT_RANGE = (1.0, 30.0)
INTERVAL_RANGE = (200, 60000)
THEMES = ("light", "dark")


def default_config_path() -> Path:
    """Settings file in the user's home directory (never inside the source tree)."""
    return Path.home() / ".smart-access-control" / "config.json"


def normalize_url(text: str) -> str:
    """Return a clean ``http://host[:port]`` URL, adding ``http://`` when missing.

    Raises:
        ValueError: if the text is not a usable HTTP address.
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("the device address is empty")
    if "://" not in text:
        text = "http://" + text
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"invalid device address: {text!r}")
    try:
        parsed.port  # raises ValueError for an invalid port
    except ValueError:
        raise ValueError(f"invalid port in address: {text!r}") from None
    return text.rstrip("/")


def validate_timeout(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("the timeout must be a number") from None
    if not TIMEOUT_RANGE[0] <= number <= TIMEOUT_RANGE[1]:
        raise ValueError(f"the timeout must be between {TIMEOUT_RANGE[0]:g} and {TIMEOUT_RANGE[1]:g} seconds")
    return number


class Config:
    """Settings with defaults. Invalid stored values fall back to the default."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path is not None else default_config_path()
        self.values: Dict[str, Any] = dict(DEFAULTS)
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                stored = json.load(handle)
        except (OSError, ValueError):
            return
        if not isinstance(stored, dict):
            return
        for key in DEFAULTS:
            if key in stored:
                try:
                    self.values[key] = self._validated(key, stored[key])
                except ValueError:
                    pass  # keep the default for this key

    @staticmethod
    def _validated(key: str, value: Any) -> Any:
        if key == "device_url":
            return normalize_url(value)
        if key == "timeout":
            return validate_timeout(value)
        if key == "update_interval":
            number = int(value)
            if not INTERVAL_RANGE[0] <= number <= INTERVAL_RANGE[1]:
                raise ValueError("update interval out of range")
            return number
        if key == "theme":
            if value not in THEMES:
                raise ValueError("unknown theme")
            return value
        raise KeyError(key)

    def __getitem__(self, key: str) -> Any:
        return self.values[key]

    def set(self, key: str, value: Any) -> None:
        """Validate, store and save a setting. Raises ValueError for a bad value."""
        self.values[key] = self._validated(key, value)
        self.save()

    def save(self) -> bool:
        """Write the settings atomically. Returns False if the file cannot be written."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
            with os.fdopen(handle, "w", encoding="utf-8") as temp_file:
                json.dump(self.values, temp_file, indent=4)
            os.replace(temp_name, self.path)
            return True
        except OSError as exc:
            print(f"Could not save the settings: {exc}")
            return False
