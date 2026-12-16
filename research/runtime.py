"""Profile a complete local Qt replay without displaying or opening a device."""

import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ultrasonic.app import Studio, C, W
from ultrasonic import RUNS
from ultrasonic.data import dump
import psutil
import numpy as np

app = W.QApplication([])
win = Studio()
win.setAttribute(C.Qt.WA_DontShowOnScreen)
win.resize(1210, 660)
win.show()
win.demo.click()
deadline = time.monotonic() + 30
while win.worker and time.monotonic() < deadline:
    app.processEvents()
    time.sleep(0.002)
assert len(win.events) == 4
cpu = time.process_time()
proc = psutil.Process()
start = time.monotonic()
times, ram = [], []
previous = -1
while win.timer.isActive() and time.monotonic() < deadline:
    app.processEvents()
    if win.idx != previous:
        previous = win.idx
        times.append(time.monotonic())
        ram.append(proc.memory_info().rss)
    time.sleep(0.001)
assert win.history.rowCount() == 4 and not win.timer.isActive()
elapsed = time.monotonic() - start
result = dict(
    seconds=elapsed,
    ticks=len(times),
    mean_hz=len(times) / elapsed,
    cpu_core_fraction=(time.process_time() - cpu) / elapsed,
    peak_working_set_mib=max(ram) / 2**20,
    tick_interval_ms=np.percentile(np.diff(times) * 1000, [50, 95, 100]).tolist(),
)
dump(RUNS / "runtime.json", result)
print(result)
win.close()
