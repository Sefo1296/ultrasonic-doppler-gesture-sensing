"""Native Qt capture of actual replay, with no hardware access or visible window."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ultrasonic import ROOT
from ultrasonic.app import C, Studio, W

if __name__ == "__main__":
    app = W.QApplication([])
    print("Desktop", app.primaryScreen().availableGeometry())
    win = Studio()
    win.setAttribute(C.Qt.WA_DontShowOnScreen)
    win.resize(1210, 660)
    win.show()
    win.demo.click()
    deadline = time.monotonic() + 20
    while win.worker and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert len(win.events) == 4, win.note.text()
    win.seek(284)
    for i, name in enumerate(["monitor", "devices", "guided", "validation", "slides"]):
        win.nav.button(i).click()
        app.processEvents()
        print(name, win.size(), win.pages.currentWidget().minimumSizeHint())
        folder = ROOT / ("docs/screens" if i in (0, 3) else ".local")
        folder.mkdir(exist_ok=True, parents=True)
        assert win.grab().save(str(folder / (name + ".png")))
    win.close()
