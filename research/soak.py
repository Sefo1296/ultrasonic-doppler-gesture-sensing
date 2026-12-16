"""Paced CPU and queue test. No audio device, tones or file playback."""

import queue
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np

from ultrasonic import RUNS
from ultrasonic.data import dump
from ultrasonic.dsp import DT, HOP, Engine
from ultrasonic.models import load
from ultrasonic.synthetic import demo


def soak(seconds=600):
    x = demo()
    engine = Engine(model=load("event_weak68_RF"))
    q = queue.Queue(16)
    counters = {"drops": 0, "max_queue": 0}
    t0 = time.perf_counter()
    cpu = time.process_time()

    def producer():
        pos = 0
        for i in range(round(seconds / DT)):
            time.sleep(max(0, t0 + i * DT - time.perf_counter()))
            if pos + HOP > len(x):
                pos = 0
            try:
                q.put_nowait((i * HOP, x[pos : pos + HOP]))
                counters["max_queue"] = max(counters["max_queue"], q.qsize())
            except queue.Full:
                counters["drops"] += 1
            pos += HOP
        q.put(None)

    threading.Thread(target=producer, daemon=True).start()
    times, delays = [], []
    while (block := q.get(timeout=3)) is not None:
        sample, buf = block
        start = time.perf_counter()
        events, _ = engine.feed(buf, sample)
        times.append(1000 * (time.perf_counter() - start))
        delays.extend([e.decision - e.end for e in events])
    elapsed = time.perf_counter() - t0
    result = dict(
        **counters,
        seconds=elapsed,
        blocks=len(times),
        events=engine.count,
        gaps=engine.gaps,
        cpu_core_fraction=(time.process_time() - cpu) / elapsed,
        processing_ms=np.percentile(times, [50, 95, 99, 100]).tolist(),
        decision_delay_from_detected_end_s=np.percentile(delays, [50, 95]).tolist(),
    )
    dump(RUNS / "soak.json", result)
    print(result)


if __name__ == "__main__":
    soak()
