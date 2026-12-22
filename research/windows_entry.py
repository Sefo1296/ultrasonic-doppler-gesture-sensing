"""Windows folder build. Optional device-free verification writes a new JSON receipt."""

import json
import sys
import time
from pathlib import Path

from ultrasonic import ROOT, models
from ultrasonic.app import SOURCES, C, Studio, W, launch
from ultrasonic.review import Review
from ultrasonic.theme import THEMES


def verify():
    app = W.QApplication([])
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.resize(1210, 660)
    w.show()
    try:
        assert ROOT == Path(sys.executable).parent
        local = bool(models.available())
        assert w.model.currentData() == ("event_weak68_RF" if local else None)
        assert not w.consent.isChecked() and not w.arm.isChecked()
        if not local:
            assert w.model.count() == 1
        from PySide6.QtGui import QPixmap

        from ultrasonic.theme import ICONS

        for icon in ["check", "up", "down", "check-dark", "up-dark", "down-dark"]:
            assert not QPixmap(f"{ICONS}/{icon}.svg").isNull(), icon
        for name in models.available():
            models.load(name)
        w.demo.click()
        assert w.demo.working and w.stage.currentIndex() == 2
        end = time.monotonic() + 45
        while w.worker and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert w.worker is None, "Replay timeout"
        assert [e.label for e in w.events] == ["LEFT", "RIGHT", "TOWARD", "AWAY"], (
            w.note.text()
        )
        assert not w.demo.working and w.stage.currentIndex() == 1
        w.pause.click()
        assert not w.timer.isActive() and w.pause.text() == "Resume"
        w.seek(80)
        w.nav.button(5).click()
        w.display.expand.click()
        app.processEvents()
        assert all(s.body.isVisible() for s in w.display.sections.values())
        assert w.pages.currentWidget().horizontalScrollBar().maximum() == 0
        w.display.expand.click()
        w.display.sections["Appearance"].toggle.click()
        w.pause.click()
        assert w.timer.isActive() and w.idx == 80 and w.pause.text() == "Pause"
        w.pause.click()
        w.nav.button(4).click()
        app.processEvents()
        assert not w.arm.isChecked()
        assert [c.currentText() for c in w.actions.values()] == [
            "Previous",
            "Next",
            "Start",
            "Exit",
        ]
        # Real classified synthetic events, including the return stroke.
        left, right = w.events[:2]
        w.arm.click()
        w.autoplay.click()
        assert w.slide_timer.isActive()
        w.autoplay.click()
        assert w.autoplay.text() == "Resume slides" and not w.slide_timer.isActive()
        w.dispatch(right)
        assert w.slide == 1
        w.dispatch(left)
        assert w.slide == 1 and w.hold.isVisible()
        for _ in range(8):
            w.slide_frame(next(frame for frame in w.frames if frame.state == "IDLE"))
        assert not w.hold.isVisible() and w.slide_prompt.text() == "READY"
        w.dispatch(right)
        assert w.slide == 2 and w.diagram.currentIndex() == 2
        w.arm.setChecked(False)
        w.seek(len(w.frames) - 1)
        review = Review(w.events, w.frames, w.info, w)
        review.open_search()
        review.search.setText("right")
        assert "RIGHT" in review.heading.text()
        assert "1 of 4" in review.summary.text()
        assert review.curves[0].getData()[0].size > 10
        w.nav.button(5).click()
        w.velocity.setYRange(0, 0.8, padding=0)
        for tile in w.display.choices.buttons():
            # Exercise the visual changes without writing user preferences.
            tile.setChecked(True)
            w.apply_display()
            app.processEvents()
            assert w.colors == tile.scheme and tile.height() >= 140
            axis = w.velocity.getAxis("left")
            assert axis.autoSIPrefixScale * axis.scale == 1.0
            assert w.pages.currentWidget().horizontalScrollBar().maximum() == 0
        for i in range(len(SOURCES)):
            w.nav.button(i).click()
            app.processEvents()
            assert not w.grab().isNull()
        sizes = [(390, 740), (800, 500), (1024, 576), (1366, 680)]
        for width, height in sizes:
            w.resize(width, height)
            for index in range(len(SOURCES)):
                w.nav.button(index).click()
                for _ in range(4):
                    app.processEvents()
                assert (w.width(), w.height()) == (width, height)
                assert w.pages.currentWidget().horizontalScrollBar().maximum() == 0
                assert w.emergency.isVisible() and w.pause.isVisible()
        if local:
            assert w.metrics["event_weak68_RF"]["n"] == 27
        assert (Path(sys._MEIPASS) / "ultrasonic/dsp.py").is_file()
        from ultrasonic.train import summary

        assert summary(["LEFT"], ["LEFT"])["correct"] == 1
        return dict(
            models=len(models.available()),
            prediction=w.info["prediction"],
            pages=len(SOURCES),
            window_sizes=sizes,
            themes=list(THEMES),
            review=True,
            replay_resume=True,
            settings_sections=len(w.display.sections),
            slide_autoplay=True,
            event_search=True,
            loading_handoff=True,
            hold_feedback=True,
            swipe_return=True,
            score=True,
            audio=False,
        )
    finally:
        w.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        import traceback

        with Path(sys.argv[2]).open("x", encoding="utf8") as report:
            try:
                json.dump(verify(), report, indent=2)
            except Exception:
                report.write(traceback.format_exc())
                sys.exit(1)
    else:
        launch()
