"""Causal stream, shared by the desktop, guided collector and benchmark."""

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from . import FS, TONES
from .data import normalize
from .spectral import DT, HOP, OFFSETS, N, centers, down, interpolate, spectrum, phase_rate

DIRECTIONS = {
    (True, False): "LEFT",
    (False, True): "RIGHT",
    (True, True): "TOWARD",
    (False, False): "AWAY",
}
EPS = 1e-18
MASK = np.abs(OFFSETS)
# Raised floor near the carrier rejects drift and stationary leakage.
FLOOR = np.where(MASK < 9, -17.0, np.where(MASK < 14, -22.0, -32.0))


@dataclass
class Frame:
    sample: int
    state: str
    snr: np.ndarray
    clipped: np.ndarray
    shifts: np.ndarray
    speed: float | None
    evidence: np.ndarray
    strength: float
    balance: np.ndarray
    centers: np.ndarray
    valid: np.ndarray
    phase_pair: str = ""

    @property
    def t(self):
        return self.sample / FS


@dataclass
class Event:
    id: int
    label: str
    dsp: str
    quality: float
    start: float
    end: float
    decision: float
    active_s: float
    span_s: float
    mean: float | None
    median: float | None
    p95: float | None
    peak: float | None
    carrier: int
    displacement: float | None
    path: float | None
    measured_s: float
    reason: str
    clip: np.ndarray | None = field(default=None, repr=False)
    model_vote: str = ""
    phase_pair: str = ""
    source: str = "DSP"

    @property
    def note(self):
        if self.reason:
            return self.reason
        if self.label == "UNKNOWN":
            return (
                "Model voted idle"
                if self.model_vote == "IDLE"
                else "Insufficient direction evidence"
            )
        if self.label in ("TOWARD", "AWAY") and self.dsp == self.label:
            return "Edge swipes can resemble depth"
        return ""

    def row(self):
        return {k: v for k, v in vars(self).items() if k != "clip"} | {"note": self.note}


def radial(df, carrier):
    return 343.0 * df / (2 * carrier)


def rejection(frames, quality, channels):
    if quality < 0.05:
        return "ambiguous motion"
    if not all(f.valid[list(channels)].all() for f in frames):
        return "model input unreliable"
    return ""


def decision(vote, dsp, phase_pair):
    # The legacy model excludes offsets below 12 Hz. Only prefer the phase
    # estimate there when BOTH tones show sustained, high-contrast motion.
    if phase_pair and phase_pair == dsp:
        return dsp, "Phase + DSP"
    return ("UNKNOWN" if vote == "IDLE" else vote), "Model"


def direction(power):
    """Integrate time first, then combine normalized microphone contrasts."""
    pos, neg = power[..., 0], power[..., 1]
    ratios = (pos - neg) / (pos + neg + EPS)
    weights = np.sqrt(np.maximum(pos + neg, 0))
    weights /= weights.max(0, keepdims=True) + EPS
    b = (ratios * weights).sum(0) / (weights.sum(0) + EPS)
    quality = float(min(abs(b)))
    return (DIRECTIONS[tuple(b > 0)] if quality >= 0.075 else "UNKNOWN"), quality


class Engine:
    def __init__(
        self,
        cal_seconds=1.6,
        mics=(0, 1, 2, 3),
        model=None,
        window=256,
        gate_sample=0,
        require_quiet=None,
    ):
        if window not in (128, 192, 256) or not mics or not set(mics) <= set(range(4)):
            raise ValueError("Unsupported window or mic selection")
        if model and model["mode"] != "event":
            raise ValueError("Use an event model for streaming")
        self.model, self.window, self.gate = model, window, gate_sample
        self.selected = np.isin(np.arange(4), mics)
        # Uncued streams must settle after calibration. Short legacy clips
        # and explicitly gated studies have their own onset conventions.
        self.require_quiet = (
            (not gate_sample and cal_seconds >= 1.6) if require_quiet is None else require_quiet
        )
        self.duration = max(12, round(cal_seconds / DT))
        self.count = self.gaps = self.lost = self.rejected = 0
        self.reset(0)

    def reset(self, sample):
        self.cursor = self.next_sample = sample
        self.pending = np.empty((0, 4))
        self.iq = np.empty((0, 4, 2), complex)
        self.raw = deque(maxlen=165)
        self.tail = np.zeros((144, 4))
        self.cal = []
        self.bg = None
        self.center = np.zeros((4, 2))
        self.weights = self.selected.astype(float)
        self.runs = []
        self.gap = self.cool = 0
        self.smooth = deque(maxlen=3)
        self.steps = 0
        self.still_needed = N // 32 if self.require_quiet else 0

    def feed(self, x, start=None, discontinuity=False):
        x = normalize(x)
        if x.shape[1] != 4:
            raise ValueError("Exactly four inputs required")
        if start is None:
            start = self.next_sample
        if start < self.next_sample:
            raise ValueError("Time moved backwards")
        out, trace = [], []
        if start != self.next_sample or discontinuity:
            if self.runs:
                self._close(out, "audio gap")
            self.gaps += 1
            self.lost += start - self.next_sample
            self.reset(start)
        self.next_sample = start + len(x)
        data = np.concatenate((self.pending, x))
        n = len(data) // HOP * HOP
        for i in range(0, n, HOP):
            frame = self._step(data[i : i + HOP], out)
            if frame is not None:
                trace.append(frame)
        self.pending = data[n:].copy()
        return out, trace

    def finish(self):
        out = []
        if self.runs:
            self._close(out, "truncated" if self.gap == 0 else "")
        return out

    def _step(self, x, out):
        self.steps += 1
        self.cursor += HOP
        self.raw.append(x.copy())
        iq = down(np.concatenate((self.tail, x)))
        self.tail = x[-144:].copy()
        self.iq = np.concatenate((self.iq, iq))[-N:]
        if len(self.iq) < N:
            return None
        p, c = spectrum(self.iq, self.window)
        clipped = (abs(x) >= 0.999).mean(0)
        floor = np.median(p[..., MASK > 120], axis=-1) + EPS
        snr = 10 * np.log10((c + EPS) / floor)
        valid = (snr > 15) & (c > 1e-12) & (clipped[:, None] < 0.002)
        t = self.cursor - round(self.window * FS / 2000)
        blank = np.full(2, np.nan)
        if self.bg is None:
            self.cal.append((p, c, self.iq))
            if self.steps >= self.duration:
                powers, carriers, blocks = map(np.stack, zip(*self.cal, strict=False))
                self.base = np.median(carriers, axis=0)
                self.bg = np.median(powers, axis=0)
                self.center = np.median([centers(b) for b in blocks], axis=0)
                self.phase_noise = np.median(
                    [phase_rate(b, self.center)[2] for b in blocks], axis=0
                )
                sample = np.concatenate(self.raw)
                with np.errstate(invalid="ignore", divide="ignore"):
                    corr = np.nan_to_num(abs(np.corrcoef(sample.T)))
                self.weights /= np.maximum(1, (corr[:, self.selected] > 0.995).sum(1))
                self.cal.clear()
            return Frame(
                t,
                "CALIBRATING",
                snr,
                clipped,
                blank,
                None,
                np.zeros((4, 2, 2)),
                0.0,
                np.zeros((4, 2)),
                self.center + TONES,
                valid,
            )
        valid &= (c > self.base * 0.0005) & (abs(self.center) < 4) & (self.base > 1e-12)
        usable = valid & self.selected[:, None]
        if not usable.any(0).all():
            if self.require_quiet:
                self.still_needed = N // 32
            if self.runs:
                self._close(out, "carrier loss")
            self.smooth.clear()
            return Frame(
                t,
                "UNKNOWN",
                snr,
                clipped,
                blank,
                None,
                np.zeros((4, 2, 2)),
                0.0,
                np.zeros((4, 2)),
                self.center + TONES,
                valid,
            )
        # Carrier-normalized, noise-subtracted power. Bound reference during a fade.
        scale = np.maximum(c, 0.1 * self.base)[..., None] + EPS
        noise = np.maximum(self.bg, floor[..., None])
        q = np.where(usable[..., None], np.maximum(p - 3 * noise, 0) / scale, 0)
        # A 128 ms Hann has a wider main lobe, even after removing complex DC.
        if self.window < 256:
            q[..., MASK < 2000 / self.window] = 0
        contrast = 10 * np.log10(q + EPS) - FLOOR
        strength = contrast.max((1, 2))
        order = strength.argsort()
        cum = np.cumsum(self.weights[order] * usable.any(1)[order])
        score = float(strength[order[np.searchsorted(cum, cum[-1] * 0.5, side="right")]])
        hit = score >= (6 if self.runs else 10)
        phase_pair = ""
        slow = np.zeros_like(usable)
        if self.window == 256:
            rate, coherence, energy = phase_rate(self.iq, self.center)
            # The 16 ms lag aliases fast Doppler. Veto it with the wideband spectrum.
            # Match the wideband gate's 4 dB hysteresis only after a phase onset.
            continuing = self.runs and self.runs[-1].phase_pair
            relative_floor = 0.0009 * (10**-0.4 if continuing else 1.0)
            slow = (
                usable
                & (coherence >= 0.90)
                & (abs(rate) >= 3.25)
                & (abs(rate) < 12.0)
                & (energy > 16 * self.phase_noise)
                & (energy > relative_floor * scale[..., 0])
                & (p[..., MASK >= 18].max(-1) < 0.3 * energy)
            )
            # Mirrored inputs share one vote. Both tones must be observable.
            votes = self.weights[:, None] * slow * np.sign(rate)
            if (abs(votes.sum(0)) >= 1.5).all():
                phase_pair = DIRECTIONS[tuple(votes.sum(0) > 0)]
                hit = True
        # Avoid letting a single deep fade dominate the vote. Keep both signs.
        reliability = self.weights[:, None] * np.clip((snr - 15) / 15, 0, 1) * usable
        evidence = np.stack([q[..., OFFSETS > 0].sum(-1), q[..., OFFSETS < 0].sum(-1)], axis=-1)
        if phase_pair:
            side = np.stack((rate > 0, rate < 0), axis=-1)
            evidence += side * (slow * energy / scale[..., 0])[..., None]
        evidence *= (reliability / np.maximum(1, evidence.sum(-1)))[:, :, None]
        balance = (evidence[..., 0] - evidence[..., 1]) / (evidence.sum(-1) + EPS)
        shifts = blank.copy()
        speed = None
        if hit:
            peak_bins = interpolate(p)
            peaks = peak_bins - self.center
            if self.window == 256:
                peaks = np.where(slow, rate, peaks)
            for j in range(2):
                good = (contrast[:, j].max(1) > -6) & (abs(balance[:, j]) > 0.15) & usable[:, j]
                if phase_pair:
                    good |= slow[:, j]
                if self.window == 256:
                    # The first spectral bin is a censoring limit, not a speed measurement.
                    good &= slow[:, j] | (abs(peak_bins[:, j]) > MASK.min())
                if good.any():
                    w = reliability[:, j] * good * np.sqrt(evidence[:, j, :].sum(1))
                    idx = peaks[:, j].argsort()
                    shifts[j] = peaks[idx[np.searchsorted(w[idx].cumsum(), w.sum() * 0.5)], j]
            self.smooth.append(shifts.copy())
            if len(self.smooth) == 3:
                for j in range(2):
                    v = np.array(self.smooth)[:, j]
                    if np.isfinite(v).all() and (v * v[-1] > 0).all():
                        shifts[j] = np.median(v)
            if np.isfinite(shifts).any():
                speed = float(np.nanmax(abs(radial(shifts, np.array(TONES)))))
        else:
            self.smooth.clear()
        frame = Frame(
            t,
            "IDLE",
            snr,
            clipped,
            shifts,
            speed,
            evidence,
            score,
            balance,
            self.center + TONES,
            valid,
            phase_pair,
        )
        if self.still_needed:
            # One full 256 ms analysis window without continuation-level motion.
            self.still_needed = N // 32 if hit or score >= 6 else self.still_needed - 1
            self.smooth.clear()
            frame.state = "SETTLING"
            frame.speed = None
            frame.shifts = blank
        elif t < self.gate:
            frame.state = "PRE-ROLL"
        elif self.cool:
            frame.state = "HOLD"
            self.cool -= 1
        elif hit:
            self.runs.append(frame)
            self.gap = 0
            frame.state = "ACTIVE" if len(self.runs) >= 7 else "CANDIDATE"
            if t - self.runs[0].sample >= 4 * FS:
                self._close(out, "duration limit")
        elif self.runs:
            self.gap += 1
            frame.state = "HOLD"
            if self.gap >= 6 or (len(self.runs) < 3 and self.gap >= 2):
                self._close(out)
        elif score < 2:
            self.bg = 0.996 * self.bg + 0.004 * np.minimum(p, 3 * self.bg + EPS)
            frame.speed = 0.0
        else:
            frame.state = "QUIET"
        return frame

    def _close(self, out, reason=""):
        frames, self.runs = self.runs, []
        self.gap = 0
        if len(frames) < 7 or (len(frames) < 12 and all(f.strength < 10 for f in frames)):
            self.rejected += 1
            return
        self.cool = 2
        self.count += 1
        start, end = frames[0].t, frames[-1].t + DT
        integrated = np.sum([f.evidence for f in frames], axis=0)
        dsp, quality = direction(integrated)
        label = dsp
        model_vote, source = "", "DSP"
        supported = sum(bool(f.phase_pair) and f.phase_pair == dsp for f in frames)
        phase_pair = dsp if quality >= 0.8 and supported >= max(15, 0.70 * len(frames)) else ""
        # Retain identical 160 ms context for training, streaming and replay.
        first = round((start - 0.16) * FS)
        last = round((end + 0.16) * FS)
        raw = np.concatenate(self.raw)
        offset = self.cursor - len(raw)
        clip = raw[max(0, first - offset) : last - offset].copy() if last <= self.cursor else None
        if self.model and not reason:
            from .models import predict

            reason = rejection(frames, quality, self.model["channels_zero_based"])
            if clip is None or len(clip) < 10240:
                reason = "insufficient context"
            if not reason:
                model_vote = predict(self.model, clip)
                label, source = decision(model_vote, dsp, phase_pair)
        if reason:
            label = "UNKNOWN"
            quality = 0.0
            source = "Rejected"
        speeds = np.array([f.speed for f in frames if f.speed is not None])
        stats = (
            [float(v) for v in [speeds.mean(), *np.percentile(speeds, [50, 95, 100])]]
            if speeds.size
            else [None] * 4
        )
        shifts = np.array([f.shifts for f in frames])
        # Commit to one carrier for the entire integral. No filling of missing hops.
        j = int(np.argmax(np.isfinite(shifts).sum(0)))
        s = shifts[:, j]
        v = radial(s[np.isfinite(s)], TONES[j])
        usable = len(v) >= 0.6 * len(frames) and not reason
        out.append(
            Event(
                self.count,
                label,
                dsp,
                quality,
                start,
                end,
                self.cursor / FS,
                len(frames) * DT,
                end - start,
                *stats,
                TONES[j],
                float(v.sum() * DT) if usable else None,
                float(abs(v).sum() * DT) if usable else None,
                len(v) * DT,
                reason,
                clip,
                model_vote,
                phase_pair,
                source,
            )
        )


def analyze(audio, cal_seconds=1.6, **kwargs):
    engine = Engine(cal_seconds=cal_seconds, **kwargs)
    events, frames = engine.feed(audio)
    return events + engine.finish(), frames


def outcome(events, frames):
    if len(events) > 1:
        return "MULTIPLE"
    if events:
        return events[0].label
    valid = [f for f in frames if f.state not in ("CALIBRATING", "SETTLING", "PRE-ROLL")]
    if not valid or sum(f.state == "UNKNOWN" for f in valid) > 0.1 * len(valid):
        return "UNKNOWN"
    return "IDLE"
