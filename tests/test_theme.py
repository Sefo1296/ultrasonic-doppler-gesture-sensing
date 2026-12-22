"""Device-free checks of the desktop palette, chart keys and packaged controls."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication

from ultrasonic.app import Studio
from ultrasonic.theme import ICONS, THEMES


def luminance(value):
    def linear(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b, _ = QColor(value).getRgbF()
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def test_readout_contrast():
    assert set(THEMES) == {"Cream", "Sage", "Graphite", "Rose", "Dusk", "Ember"}
    for c in THEMES.values():
        pairs = [
            (bg, ink)
            for bg in (c.paper, c.canvas)
            for ink in (c.ink, c.muted, c.left, c.right, c.speed, c.warning)
        ]
        pairs.extend([(c.selection, c.ink), (c.success, c.left)])
        for bg, ink in pairs:
            low, high = sorted((luminance(bg), luminance(ink)))
            ratio = (high + 0.05) / (low + 0.05)
            assert ratio >= 4.5, (c.name, bg, ink, ratio)


def test_monitor_keys_and_controls(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ultrasonic.app.audio.devices", list)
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
