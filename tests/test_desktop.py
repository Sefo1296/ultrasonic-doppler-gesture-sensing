"""Native widgets without showing windows or touching audio hardware."""

import time

import pytest
from PySide6 import QtCore as C
from PySide6 import QtWidgets as W
from scipy.io import wavfile

from ultrasonic import FS
from ultrasonic.app import Studio
from ultrasonic.synthetic import synth


@pytest.fixture(scope="module")
def app():
    return W.QApplication.instance() or W.QApplication([])


def wait(app, w):
    limit = time.monotonic() + 15
    while w.worker is not None and time.monotonic() < limit:
        app.processEvents()
        time.sleep(0.008)
    assert w.worker is None


def window(app):
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.resize(1180, 655)
    w.show()
    app.processEvents()
    return w


def test_replay_and_demo(app, tmp_path):
    w = window(app)
    try:
        assert not w.arm.isChecked() and not w.consent.isChecked()
        w.demo.click()
        wait(app, w)
        assert w.frames and len(w.events) == 4, w.note.text()
        w.pause.click()
        assert not w.timer.isActive()
        w.seek(180)
        assert w.history.rowCount() == 2
        w.seek(0)
        assert w.history.rowCount() == 0
        w.dispatch(w.events[1])
        assert w.slide == 0
        w.arm.setChecked(True)
        w.dispatch(w.events[1])
        assert w.slide == 1
        w.dispatch(w.events[1])
        assert w.slide == 1
        for i in range(5):
            w.nav.button(i).click()
            app.processEvents()
            assert w.pages.currentIndex() == i
            assert not w.grab().isNull()
        assert w.size().width() <= 1200 and w.size().height() <= 665
        w.emergency.click()
        assert not w.arm.isChecked() and w.speed.text() == "—"
        w.start.click()
        assert w.pages.currentIndex() == 1 and not w.busy()
        w.load_file(tmp_path / "missing.wav")
        wait(app, w)
        assert w.status.text() == "STOPPED" and not w.frames
    finally:
        w.close()


def test_local_file(app, tmp_path):
    w = window(app)
    try:
        file = tmp_path / "example.wav"
        wavfile.write(file, FS, synth([(2, 0.7, 32, -35)], seconds=3.5))
        w.model.setCurrentIndex(0)
        w.load_file(file)
        wait(app, w)
        assert w.info["prediction"] == "LEFT", w.note.text()
        w.seek(len(w.frames) - 2)
        w.tick()
        assert w.indicator.text() == "END" and w.history.rowCount() == 1
        w.pause_playback()
        assert w.timer.isActive()
    finally:
        w.close()
