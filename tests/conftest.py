import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(scope="session", autouse=True)
def windows_offscreen_fonts():
    """Qt's offscreen backend on Windows can start with no system font database."""
    if sys.platform != "win32" or os.getenv("QT_QPA_PLATFORM") != "offscreen":
        return None
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    if not QFontDatabase.families():
        directory = Path(os.environ["WINDIR"]) / "Fonts"
        for name in ("segoeui", "segoeuib", "seguisb", "georgia", "georgiab"):
            QFontDatabase.addApplicationFont(str(directory / f"{name}.ttf"))
    return app


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path, monkeypatch):
    """A UI test must never save its settings or slide mappings in the user's profile."""
    from ultrasonic import app

    monkeypatch.setattr(app, "DISPLAY", tmp_path / "display.json")
    monkeypatch.setattr(app, "PROFILE", tmp_path / "devices.json")
