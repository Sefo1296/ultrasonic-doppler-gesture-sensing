"""Windows folder build. Optional device-free verification writes a new JSON receipt."""

import json
import sys
import time
from pathlib import Path

from ultrasonic import ROOT, models
from ultrasonic.app import C, Studio, W, launch
from ultrasonic.review import Review


def verify():
    app = W.QApplication([])
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.resize(1210, 660)
    w.show()
    try:
        assert ROOT == Path(sys.executable).parent
        assert w.model.currentData() == "event_weak68_RF" and not w.consent.isChecked()
        from ultrasonic.theme import ICONS
        from PySide6.QtGui import QPixmap

        for icon in ["check", "up", "down"]:
            assert not QPixmap(f"{ICONS}/{icon}.svg").isNull(), icon
        for name in models.available():
            models.load(name)
        w.demo.click()
        end = time.monotonic() + 45
        while w.worker and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert w.worker is None, "Replay timeout"
        assert [e.label for e in w.events] == ["LEFT", "RIGHT", "TOWARD", "AWAY"], w.note.text()
        # Real classified synthetic events, including the return stroke.
        left, right = w.events[:2]
        w.arm.setChecked(True)
        w.dispatch(right)
        assert w.slide == 1
        w.dispatch(left)
        assert w.slide == 1
        for _ in range(8):
            w.slide_frame(next(frame for frame in w.frames if frame.state == "IDLE"))
        w.dispatch(right)
        assert w.slide == 2
        w.arm.setChecked(False)
        w.seek(len(w.frames) - 1)
        review = Review(w.events, w.frames, w.info, w)
        review.inspect(1)
        assert review.curves[0].getData()[0].size > 10
        for i in range(5):
            w.nav.button(i).click()
            app.processEvents()
            assert not w.grab().isNull()
        assert w.metrics["event_weak68_RF"]["n"] == 27
        assert (Path(sys._MEIPASS) / "ultrasonic/dsp.py").is_file()
        from ultrasonic.train import summary

        assert summary(["LEFT"], ["LEFT"])["correct"] == 1
        return dict(
            models=len(models.available()),
            prediction=w.info["prediction"],
            pages=5,
            review=True,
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
