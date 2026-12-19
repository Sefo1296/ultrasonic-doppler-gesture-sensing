"""Desktop interaction checks with no audio I/O or foreground windows."""

import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QAbstractAnimation, QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from ultrasonic.app import Studio
from ultrasonic.review import Review
from ultrasonic.slides import QUIET_FRAMES


@pytest.fixture
def window(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ultrasonic.app.audio.devices", list)
    w = Studio()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1180, 655)
    w.show()
    app.processEvents()
    try:
        yield w
    finally:
        w.close()
        app.processEvents()


def test_mapping_groups_fit_short_display(window):
    w = window
    for index in (1, 2, 3, 4):
        w.nav.button(index).click()
        QApplication.processEvents()
        area = w.pages.currentWidget()
        assert area.verticalScrollBar().maximum() == area.horizontalScrollBar().maximum() == 0
    assert w.quality.verticalScrollBar().maximum() == 0
    assert w.width() <= 1200 and w.height() <= 665
    assert [combo.currentText() for combo in w.actions.values()] == [
        "Previous",
        "Next",
        "Start",
        "Exit",
    ]
    widths = set()
    previous = None
    for gesture, combo in w.actions.items():
        (caption,) = [c for c in area.findChildren(QLabel) if c.buddy() is combo]
        assert gesture in caption.text() and gesture.title() in combo.accessibleName()
        assert combo.x() == caption.x()
        assert 0 <= combo.y() - caption.geometry().bottom() <= 8
        if previous:
            assert combo.x() - previous.geometry().right() >= 16
        previous = combo
        widths.add(combo.width())
    assert max(widths) - min(widths) <= 1
    for i in range(4):
        w.slide = i
        w.show_slide()
        QApplication.processEvents()
        assert (
            area.horizontalScrollBar().maximum()
            == area.verticalScrollBar().maximum()
            == 0
        )
        assert w.diagram.currentIndex() == i and not w.diagram.grab().isNull()


def test_motion_can_be_interrupted_or_disabled(window):
    w = window
    w.motion.setChecked(True)
    for i in [2, 3, 1, 4]:
        w.nav.button(i).click()
        assert w.pages.currentIndex() == i
        w.tabs.glide.setCurrentTime(55)
    w.tabs.glide.setCurrentTime(w.tabs.glide.duration())
    assert w.tabs.pill == QRectF(w.nav.checkedButton().geometry())
    assert not w.arm.isChecked()
    QTest.keyClick(w.arm, Qt.Key_Space)
    assert w.arm.isChecked() and w.slide_prompt.text() == "READY"
    w.arm.slide.setCurrentTime(40)
    assert 0 < w.arm.position < 1
    w.emergency.click()
    assert not w.arm.isChecked() and w.slide_prompt.text() == "PREVIEW"
    w.motion.setChecked(False)
    assert w.arm.position == 0
    QTest.mouseClick(w.arm, Qt.LeftButton)
    assert w.arm.position == 1
    w.nav.button(2).click()
    w.resize(1240, 700)
    QApplication.processEvents()
    assert w.tabs.glide.state() == QAbstractAnimation.Stopped
    assert w.tabs.pill == QRectF(w.nav.checkedButton().geometry())


def test_hold_meter_follows_detector_frames(window):
    w = window
    w.nav.button(4).click()
    w.arm.click()
    for direction in ("RIGHT", "LEFT"):
        w.dispatch(
            SimpleNamespace(label=direction, dsp=direction, quality=1, reason="")
        )
    assert w.hold.isVisible() and w.hold.value() == 0
    for i in range(1, QUIET_FRAMES):
        w.slide_frame(SimpleNamespace(state="IDLE"))
        assert w.hold.value() == i
    w.slide_frame(SimpleNamespace(state="ACTIVE"))
    assert w.hold.value() == 0 and w.slide_prompt.text() == "HOLD STILL"
    for _ in range(QUIET_FRAMES):
        w.slide_frame(SimpleNamespace(state="QUIET"))
    assert not w.hold.isVisible() and w.slide_prompt.text() == "READY"
    assert w.slide == 1


@pytest.mark.parametrize("cancel", [True, False])
def test_replay_loading_recovers(window, tmp_path, cancel):
    w = window
    w.motion.setChecked(True)

    def job(send, stop):
        if cancel:
            stop.wait(2)
        else:
            raise ValueError("Unreadable file")

    w.file = None if cancel else tmp_path / "bad.wav"
    w.run("ANALYZING", job)
    active = w.demo if cancel else w.open
    assert active.working and not active.isEnabled() and w.stage.currentIndex() == 2
    assert active.sweep.state() == QAbstractAnimation.Running
    if cancel:
        w.stop()
        assert not active.working
    limit = time.monotonic() + 5
    while w.worker and time.monotonic() < limit:
        QTest.qWait(10)
    assert w.worker is None and w.status.text() == "STOPPED"
    assert active.isEnabled() and active.text() == active.idle_text
    assert active.sweep.state() == QAbstractAnimation.Stopped
    assert w.stage.currentIndex() == 0 and not w.timer.isActive()
    if not cancel:
        assert w.note.text() == "Unreadable file"


def test_search_results_clear_and_recover(window):
    w = window
    w.motion.setChecked(True)
    events = [
        SimpleNamespace(
            id=n,
            label=label,
            model_vote=label,
            dsp=dsp,
            source="Model",
            phase_pair="",
            start=1.0,
            end=1.5,
            decision=1.8,
            active_s=0.5,
            quality=1,
            mean=0.2,
            peak=0.3,
            displacement=0.08,
            carrier=18500,
            measured_s=0.3,
            note="",
        )
        for n, label, dsp in [(1, "RIGHT", "LEFT"), (10, "LEFT", "LEFT")]
    ]
    frames = [SimpleNamespace(t=1 + i / 10, shifts=[10, 9]) for i in range(5)]
    d = Review(events, frames, {}, w)
    d.setAttribute(Qt.WA_DontShowOnScreen)
    d.show()
    QApplication.processEvents()
    try:
        d.search_btn.click()
        d.expand.setCurrentTime(d.expand.duration())
        QApplication.processEvents()
        assert d.search.isVisible() and d.search.width() > 150
        for query in ("#1", "rIgHt", "#01 model left"):
            d.search.setText(query)
            assert "1 of 2" in d.summary.text() and d.rows.currentRow() == 1
            assert d.heading.text().startswith("#01")
        d.search.setText("away")
        assert d.rows.currentRow() == -1 and d.chart.isHidden()
        assert d.curves[0].getData()[0] is None and not d.votes.text()
        d.search.setText("#10")
        assert d.rows.currentRow() == 0 and not d.chart.isHidden()
        assert len(d.curves[0].getData()[0]) == 5
        QTest.keyClick(d.search, Qt.Key_Escape)
        d.expand.setCurrentTime(d.expand.duration())
        assert d.isVisible() and d.search.isHidden() and not d.search.text()
        assert all(not d.rows.isRowHidden(i) for i in range(2))
        w.motion.setChecked(False)
        d.open_search()
        assert d.search.isVisible() and d.expand.state() == QAbstractAnimation.Stopped
        d.close()
        assert not d.isVisible()
    finally:
        d.accept()
