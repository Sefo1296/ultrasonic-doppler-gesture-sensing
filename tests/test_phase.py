"""Analytical slow-motion and negative controls, independent of local bundles."""

import numpy as np
import pytest

from ultrasonic import FS, TONES
from ultrasonic.dsp import analyze, outcome, radial
from ultrasonic.synthetic import synth


@pytest.mark.parametrize(
    "a,b,label", [(5.4, 5.54, "TOWARD"), (-5.4, -5.54, "AWAY"), (4, -6, "LEFT"), (-6, 4, "RIGHT")]
)
def test_slow_phase_resolves_sub_bin(a, b, label, monkeypatch):
    import ultrasonic.models as models

    monkeypatch.setattr(models, "predict", lambda *args: "IDLE")
    model = {"mode": "event", "channels_zero_based": [2, 3]}
    base = synth(seconds=6, seed=643)
    x = base + 0.32 * (synth([(2, 3, a, b)], seconds=6, seed=643) - base)
    ev, fr = analyze(x, model=model)
    assert outcome(ev, fr) == label
    event = ev[0]
    assert event.phase_pair == event.dsp == label and event.model_vote == "IDLE"
    assert event.source == "Phase + DSP"
    assert event.displacement == pytest.approx(
        3 * radial((a, b)[TONES.index(event.carrier)], event.carrier), abs=0.02
    )
    steady = [f for f in fr if 2.3 < f.t < 4.7]
    assert np.allclose([f.shifts for f in steady], [a, b], atol=0.2)
    assert event.measured_s >= 2.7


def test_slow_reject_common_amplitude_change_and_one_input():
    x = synth(seconds=6, seed=41)
    t = np.arange(len(x)) / FS
    am = 1 + 0.4 * np.sin(2 * np.pi * 5 * t) * ((t > 2) & (t < 5))
    assert outcome(*analyze(x * am[:, None])) == "IDLE"
    y = synth([(2, 3, 5, 5)], seconds=6, seed=41)
    x[:, 0] = y[:, 0]
    for test in (x, np.repeat(y[:, :1], 4, axis=1)):
        ev, fr = analyze(test)
        assert not any(f.phase_pair for f in fr)
        assert not ev


def test_wideband_veto_and_stationary_offset():
    # 67.5 Hz aliases to +5 Hz in the decimated lag estimator.
    _, fr = analyze(synth([(2, 1, 67.5, 67.5)]))
    f = min(fr, key=lambda f: abs(f.t - 2.5))
    assert np.allclose(f.shifts, 67.5, atol=0.2) and not f.phase_pair
    t = np.arange(FS * 4) / FS
    x = np.sum(
        [0.035 * np.sin(2 * np.pi * (tone + 0.75) * t[:, None] + np.arange(4)) for tone in TONES],
        axis=0,
    )
    assert outcome(*analyze(x)) == "IDLE"


def test_weak_continuous_motion_holds_through_shallow_fade():
    x = synth(seconds=6, seed=12)
    echo = synth([(2, 3, 5.5, 5.5)], seconds=6, seed=12) - x
    t = np.arange(len(x)) / FS
    # The middle is below the onset floor but still supports coherent motion.
    gain = 0.075 - 0.030 * np.exp(-(((t - 3.5) / 0.55) ** 2))
    ev, fr = analyze(x + (gain / 0.48)[:, None] * echo)
    assert outcome(ev, fr) == "TOWARD" and ev[0].active_s > 2.7
    # A signal held at the minimum from the start must not open the phase gate.
    assert outcome(*analyze(x + (0.045 / 0.48) * echo)) == "IDLE"


def test_uncued_stream_requires_quiet_before_a_decision():
    # Motion during startup, then a clean pause and a single intentional swipe.
    x = synth([(1.62, 0.62, 25, 26), (3.2, 0.85, -24, 27)], seconds=5)
    old, _ = analyze(x, require_quiet=False)
    ev, fr = analyze(x)
    assert len(old) == 2
    assert [e.label for e in ev] == ["RIGHT"]
    assert all(f.speed is None for f in fr if f.state == "SETTLING")
    assert any(f.state == "SETTLING" and f.t > 2.15 for f in fr)
    assert outcome(*analyze(x[: round(FS * 2.2)])) == "UNKNOWN"
