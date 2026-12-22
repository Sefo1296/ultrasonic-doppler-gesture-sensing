"""Window and interaction checks for real Qt widgets without hardware."""

import time

import pytest
from PySide6 import QtCore as C
from PySide6 import QtWidgets as W

from ultrasonic.app import SOURCES, Studio
from ultrasonic.readings import AttemptHistory
from ultrasonic.review import Review


def settle():
    for _ in range(5):
        W.QApplication.processEvents()


@pytest.fixture
def studio(monkeypatch):
    qt = W.QApplication.instance() or W.QApplication([])
    monkeypatch.setattr("ultrasonic.app.audio.devices", list)
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.motion.setChecked(False)
    w.show()
    settle()
    try:
        yield w
    finally:
        w.close()
        qt.processEvents()


def check_page(w, index):
    w.nav.button(index).click()
    settle()
    area = w.pages.currentWidget()
    assert area.horizontalScrollBar().maximum() == 0, (w.width(), SOURCES[index])
    assert w.selector.currentIndex() == index
    for button in (w.pause, w.emergency):
        assert button.isVisible()
        rect = C.QRect(button.mapTo(w, C.QPoint()), button.size())
        assert w.rect().contains(rect)


def test_workspace_reflows_without_losing_controls(studio):
    w = studio
    w.display.expand.click()
    w.actions["LEFT"].setCurrentText("Pause")
    w.cm.setText("15")
    w.slide = 3
    w.show_slide()
    for width, height in [
        (1180, 655),
        (800, 480),
        (390, 755),
        (320, 540),
        (640, 1024),
        (1024, 576),
        (1366, 680),
        (2560, 920),
    ]:
        w.resize(width, height)
        settle()
        assert w.size() == C.QSize(width, height)
        for index in range(len(SOURCES)):
            check_page(w, index)
        assert w.selector.isVisible() != w.tabs.isVisible()
        assert w.shell.width() <= 1720
        assert w.slide == 3 and w.cm.text() == "15"
        assert w.actions["LEFT"].currentText() == "Pause"
        tiles = w.display.choices.buttons()
        assert all(tile.isVisible() and tile.width() >= 110 for tile in tiles)
        assert all(
            not left.geometry().intersects(right.geometry())
            for i, left in enumerate(tiles)
            for right in tiles[i + 1 :]
        )
    assert not w.arm.isChecked() and not w.consent.isChecked()


def test_narrow_replay_and_dialogs(studio, tmp_path):
    w = studio
    w.resize(390, 660)
    w.demo.click()
    end = time.monotonic() + 15
    while w.worker and time.monotonic() < end:
        W.QApplication.processEvents()
        time.sleep(0.005)
    assert not w.worker and w.frames
    w.seek(155)
    for width in (390, 800, 1180, 480):
        w.resize(width, 655)
        check_page(w, 0)
        assert w.idx == 155 and w.pause.text() == "Resume"
        for frame in w.stage.currentWidget().findChildren(W.QFrame, "card"):
            assert frame.height() >= frame.minimumSizeHint().height()
        if width >= 1180:
            assert not w.pages.currentWidget().verticalScrollBar().maximum()
    for dialog in (
        Review(w.events, w.frames, w.info, w),
        AttemptHistory(tmp_path, [], w),
    ):
        dialog.setAttribute(C.Qt.WA_DontShowOnScreen)
        dialog.resize(390, 540)
        dialog.show()
        if isinstance(dialog, Review):
            dialog.open_search()
            dialog.search.setText("right")
            assert "RIGHT" in dialog.heading.text()
        settle()
        assert dialog.width() == 390
        assert dialog.findChild(W.QScrollArea).horizontalScrollBar().maximum() == 0
        dialog.close()


def test_presentation_restores_workspace(studio):
    w = studio
    w.resize(960, 590)
    w.selector.activated.emit(4)
    settle()
    assert w.pages.currentIndex() == 4
    w.present.click()
    settle()
    assert w.presenting and w.isFullScreen()
    assert not w.mappings.isVisible() and not w.selector.isVisible()
    assert w.emergency.isVisible() and w.exit_present.isVisible()
    w.manual_keys[1].activated.emit()
    assert w.slide == 1 and not w.arm.isChecked()
    w.exit_present.click()
    settle()
    assert not w.isFullScreen() and w.mappings.isVisible()
    assert w.size() == C.QSize(960, 590)
    w.present.click()
    w.stop()
    assert not w.presenting and not w.arm.isChecked()


def test_signal_only_portrait(monkeypatch, tmp_path):
    from ultrasonic import app

    qt = W.QApplication.instance() or W.QApplication([])
    monkeypatch.setattr(app, "RUNS", tmp_path)
    monkeypatch.setattr(app.models, "available", list)
    monkeypatch.setattr(app.audio, "devices", list)
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.resize(320, 590)
    w.show()
    try:
        w.display.expand.click()
        for i in range(len(SOURCES)):
            check_page(w, i)
        assert w.model.count() == 1 and "Validation" not in w.display.sections
    finally:
        w.close()
        qt.processEvents()
