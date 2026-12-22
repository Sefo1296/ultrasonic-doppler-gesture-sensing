"""Explicit device selection. Audio callback only moves bounded buffers and plays a table."""

import queue
import threading
import time

import numpy as np
import sounddevice as sd

from . import FS, TONES
from .spectral import HOP


def devices():
    hosts = sd.query_hostapis()
    return [
        dict(
            index=i,
            name=d["name"],
            host=hosts[d["hostapi"]]["name"],
            inputs=d["max_input_channels"],
            outputs=d["max_output_channels"],
            default_rate=d["default_samplerate"],
        )
        for i, d in enumerate(sd.query_devices())
    ]


def check(inp, out, amp):
    if not 0 < amp <= 0.075:
        raise ValueError("Choose an amplitude above 0 and at most 0.075")
    ds = devices()
    if not (0 <= inp < len(ds) and 0 <= out < len(ds)):
        raise ValueError("Select both audio devices")
    if ds[inp]["host"] != ds[out]["host"]:
        raise ValueError("Choose the same host API on both sides")
    sd.check_input_settings(inp, channels=4, samplerate=FS, dtype="float32")
    sd.check_output_settings(out, channels=2, samplerate=FS, dtype="float32")
    return dict(input=ds[inp], output=ds[out], amplitude=amp, rate=FS)


class Duplex:
    def __init__(self, inp, out, amp=0.035, route=None):
        self.profile = check(inp, out, amp)
        self.device = inp, out
        self.blocks = queue.Queue(16)
        self.closing = threading.Event()
        self.done = threading.Event()
        self.samples = self.drops = self.warnings = self.overflow = self.underflow = 0
        self.route = route
        # HOP is an integer number of cycles on both carriers.
        freq = TONES if route is None else (550, 770)
        size = HOP if route is None else FS
        self.tone = (amp * np.sin(2 * np.pi * np.outer(np.arange(size + HOP), freq) / FS)).astype(
            "float32"
        )
        if route is not None:
            self.tone[:, 1 - route] = 0
        self.ramp = np.sin(np.linspace(0, np.pi / 2, HOP))[:, None].astype("float32") ** 2

    def callback(self, indata, outdata, frames, timing, status):
        if frames != HOP:
            outdata.fill(0)
            raise sd.CallbackAbort
        j = 0 if self.route is None else self.samples % FS
        outdata[:] = self.tone[j : j + frames]
        if not self.samples:
            outdata *= self.ramp
        if self.closing.is_set():
            outdata *= self.ramp[::-1]
            raise sd.CallbackStop
        if status:
            self.warnings += 1
            self.overflow += int(status.input_overflow)
            self.underflow += int(status.output_underflow)
        try:
            self.blocks.put_nowait((self.samples, indata.copy(), bool(status), time.monotonic()))
        except queue.Full:
            self.drops += frames
        self.samples += frames

    def __enter__(self):
        self.stream = sd.Stream(
            device=self.device,
            samplerate=FS,
            channels=(4, 2),
            blocksize=HOP,
            dtype="float32",
            callback=self.callback,
            finished_callback=self.done.set,
        )
        try:
            if self.stream.samplerate != FS:
                raise RuntimeError("Device changed sample rate")
            self.profile["effective_rate"] = self.stream.samplerate
            self.profile["latency_s"] = list(self.stream.latency)
            self.stream.start()
            return self
        except BaseException:
            self.stream.close()
            raise

    def get(self):
        try:
            start, x, warning, at = self.blocks.get(timeout=1.0)
        except queue.Empty as err:
            raise RuntimeError("No audio received. Check device or microphone permission.") from err
        if time.monotonic() - at > 0.45:
            raise RuntimeError("Audio worker stalled. Stream stopped.")
        return start, x, warning

    def __exit__(self, *_):
        self.closing.set()
        try:
            if not self.done.wait(0.35):
                self.stream.abort()
        finally:
            self.stream.close()


def live(settings, engine, stop, notify):
    offset = engine.next_sample
    with Duplex(*settings) as stream:
        while not stop.is_set():
            i, x, bad = stream.get()
            ev, frames = engine.feed(x, offset + i, bad)
            if frames or ev or bad:
                for e in ev:
                    e.clip = None
                notify(
                    frames[-1] if frames else None,
                    ev,
                    dict(
                        timestamp=time.monotonic(),
                        warnings=stream.warnings,
                        drops=stream.drops,
                        overflow=stream.overflow,
                        underflow=stream.underflow,
                        gaps=engine.gaps,
                        rate=stream.profile["effective_rate"],
                    ),
                )
