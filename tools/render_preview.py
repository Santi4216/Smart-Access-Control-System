"""Render a preview image of the main window with SIMULATED data (no device needed).

The state shown (connected, door closed, window 1 open, window 2 closed) is made up
for the picture; it is not a capture from the real prototype.

Usage:  python tools/render_preview.py [output.png] [light|dark]
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtWidgets import QApplication  # noqa: E402

from smart_access_control.config import Config  # noqa: E402
from smart_access_control.gui import MainWindow  # noqa: E402


def render(output: str, theme: str = "light") -> None:
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        config = Config(Path(tmp) / "config.json")
        config.set("theme", theme)
        window = MainWindow(config, start_polling=False)
        window.on_connection_changed(True, "Connected")
        window.on_status({"door": False, "window1": True, "window2": False})
        window.show()
        app.processEvents()
        window.grab().save(output)
        window.poller.stop()
        window.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets", "interface-preview.png")
    render(target, sys.argv[2] if len(sys.argv) > 2 else "light")
    print(f"Saved {target}")
