"""Device-free checks of the desktop palette, chart keys and packaged controls."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication

from ultrasonic.app import Studio
from ultrasonic.theme import CANVAS, CLAY, ICONS, INK, MUTED, PAPER, PINE, PLUM, WARNING


def luminance(value):
    def linear(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b, _ = QColor(value).getRgbF()
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def test_readout_contrast():
    for background in (PAPER, CANVAS):
        for ink in (INK, MUTED, PINE, CLAY, PLUM, WARNING):
            ratio = (luminance(background) + 0.05) / (luminance(ink) + 0.05)
            assert ratio >= 4.5, (background, ink, ratio)


def test_monitor_keys_and_controls(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ultrasonic.app.audio.devices", lambda: [])
    studio = Studio()
    try:
        for name in ("down", "up", "check"):
            assert not QPixmap(f"{ICONS}/{name}.svg").isNull()
        assert studio.lcurve.opts["pen"].style() == Qt.SolidLine
        assert studio.rcurve.opts["pen"].style() == Qt.DashLine
        assert not studio.velocity.getAxis("left").autoSIPrefix
        assert not studio.consent.isChecked()
        assert not studio.arm.isChecked()
    finally:
        studio.close()
        app.processEvents()
