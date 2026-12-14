"""Common test setup: headless Qt, import path and a single shared QApplication."""
import faulthandler
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
faulthandler.dump_traceback_later(180, exit=True)   # never hang forever

_app = None


def get_app():
    from PyQt5.QtWidgets import QApplication
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def wait_until(condition, timeout=5.0, step=0.01):
    """Process Qt events until ``condition()`` is true. Returns the final value."""
    import time
    app = get_app()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
        time.sleep(step)
    app.processEvents()
    return bool(condition())
