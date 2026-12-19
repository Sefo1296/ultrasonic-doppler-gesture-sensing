"""Native Qt capture of actual replay, with no hardware access or visible window."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ultrasonic import ROOT
from ultrasonic.app import C, Review, Studio, W

if __name__ == "__main__":
    app = W.QApplication([])
    print("Desktop", app.primaryScreen().availableGeometry())
    win = Studio()
    win.setAttribute(C.Qt.WA_DontShowOnScreen)
    win.resize(1210, 660)
    win.display.choices.button(0).setChecked(True)
    win.apply_display()
    win.motion.setChecked(False)
    win.show()
    folder = ROOT / "docs/screens/v1.5"
    folder.mkdir(exist_ok=True, parents=True)
    app.processEvents()
    assert win.grab().save(str(folder / "welcome.png"))
    win.demo.click()
    deadline = time.monotonic() + 20
    while win.worker and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert len(win.events) == 4, win.note.text()
    win.seek(284)
    for i, name in enumerate(
        ["monitor", "devices", "guided", "validation", "slides", "settings"]
    ):
        win.nav.button(i).click()
        app.processEvents()
        print(name, win.size(), win.pages.currentWidget().minimumSizeHint())
        if i == 4:
            win.arm.click()
            win.dispatch(win.events[1])
            app.processEvents()
        if i == 2:
            win.trials.setCurrentIndex(2)
            app.processEvents()
        assert win.grab().save(str(folder / (name + ".png")))
    review = Review(win.events, win.frames, win.info, win)
    review.setAttribute(C.Qt.WA_DontShowOnScreen)
    review.show()
    review.open_search()
    review.search.setText("right")
    app.processEvents()
    assert review.grab().save(str(folder / "review.png"))
    assert review.curves[0].getData()[0].size > 15
    review.close()
    for index, page, name in [(1, 2, "sage"), (2, 0, "graphite")]:
        win.display.choices.button(index).setChecked(True)
        win.apply_display()
        win.nav.button(page).click()
        app.processEvents()
        assert win.grab().save(str(folder / (name + ".png")))
    win.close()
