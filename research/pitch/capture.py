"""Capture the pitch's theme examples using silent generated audio and no profile."""

import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ultrasonic import app as studio


def capture():
    qt = studio.W.QApplication([])
    target = ROOT / "docs/screens/v1.5.1"
    target.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory() as temp,
        patch.object(studio, "DISPLAY", Path(temp) / "display.json"),
        patch.object(studio, "PROFILE", Path(temp) / "devices.json"),
        patch.object(studio.audio, "devices", list),
        patch.object(studio.models, "available", list),
    ):
        w = studio.Studio()
        w.setAttribute(studio.C.Qt.WA_DontShowOnScreen)
        w.motion.setChecked(False)
        w.resize(1180, 655)
        w.show()
        qt.processEvents()
        assert w.model.currentData() is None
        w.demo.click()
        end = time.monotonic() + 35
        while w.worker and time.monotonic() < end:
            qt.processEvents()
            time.sleep(0.01)
        assert [e.label for e in w.events] == ["LEFT", "RIGHT", "TOWARD", "AWAY"]
        w.seek(284)
        w.trials.setCurrentIndex(1)
        for theme, page, name in [
            ("Dusk", 5, "settings"),
            ("Dusk", 0, "monitor"),
            ("Rose", 2, "guided"),
        ]:
            tile = next(
                b for b in w.display.choices.buttons() if b.scheme.name == theme
            )
            tile.click()
            w.nav.button(page).click()
            qt.processEvents()
            assert w.velocity.getAxis("left").autoSIPrefixScale == 1.0
            assert w.grab().save(str(target / (name + ".png")))
        w.close()


if __name__ == "__main__":
    capture()
