"""HTTP protocol spoken by the ESP32 access controller.

The paths and values below are defined by the device firmware, so they are kept
exactly as the device expects them (they are Spanish words). Everything else in
the application uses the English names defined here.

Protocol (as used by the original application):

    GET  /estado                          -> JSON with the state of each device
    POST /puerta?accion=abrir|cerrar      -> open or close the door
    POST /ventana?numero=1|2&accion=...   -> open or close window 1 or 2

The status JSON is an object whose keys are ``puerta``, ``ventana1`` and
``ventana2`` with the value ``"abierta"`` (open) or ``"cerrada"`` (closed).
"""
from typing import Any, Dict, Optional

STATUS_PATH = "/estado"
DOOR_PATH = "/puerta"
WINDOW_PATH = "/ventana"

ACTION_OPEN = "abrir"
ACTION_CLOSE = "cerrar"
STATE_OPEN = "abierta"
STATE_CLOSED = "cerrada"

# Application device names -> keys used in the device JSON.
DEVICES = ("door", "window1", "window2")
JSON_KEYS = {"door": "puerta", "window1": "ventana1", "window2": "ventana2"}


def parse_status(payload: Any) -> Dict[str, Optional[bool]]:
    """Convert the status JSON into ``{device: True (open) | False (closed) | None (unknown)}``.

    A missing key or an unrecognised value is reported as ``None`` (unknown)
    instead of being assumed closed: showing an unknown door as closed would
    be misleading in an access control application.

    Raises:
        ValueError: if the payload is not a JSON object.
    """
    if not isinstance(payload, dict):
        raise ValueError("the status response is not a JSON object")
    states: Dict[str, Optional[bool]] = {}
    for device in DEVICES:
        value = payload.get(JSON_KEYS[device])
        if value == STATE_OPEN:
            states[device] = True
        elif value == STATE_CLOSED:
            states[device] = False
        else:
            states[device] = None
    return states


def command_request(device: str, open_device: bool):
    """Return ``(path, params)`` of the POST request for a command.

    Raises:
        ValueError: if the device name is unknown.
    """
    action = ACTION_OPEN if open_device else ACTION_CLOSE
    if device == "door":
        return DOOR_PATH, {"accion": action}
    if device in ("window1", "window2"):
        return WINDOW_PATH, {"numero": device[-1], "accion": action}
    raise ValueError(f"unknown device: {device!r}")
