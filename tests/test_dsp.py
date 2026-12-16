import numpy as np
import pytest

from ultrasonic.dsp import FS, HOP, Engine, analyze, outcome, radial
from ultrasonic.geometry import velocity
from ultrasonic.spectral import OFFSETS, down
from ultrasonic.synthetic import synth


@pytest.mark.parametrize(
    "left,right,label",
    [(11, -11, "LEFT"), (-65, 57, "RIGHT"), (11, 12, "TOWARD"), (-160, -155, "AWAY")],
)
def test_signed_tracking(left, right, label):
    x = synth([(2.2, 1, left, right)])
    ev, fr = analyze(x)
    assert [e.label for e in ev] == [label]
    e = ev[0]
    f = min(fr, key=lambda f: abs(f.t - 2.7))
    assert np.allclose(f.shifts, [left, right], atol=0.5)
    assert f.speed == pytest.approx(
        max(abs(radial(left, 18500)), abs(radial(right, 19000))), abs=0.005
    )
    assert e.path >= abs(e.displacement) - 1e-9
    assert e.displacement == pytest.approx(radial(left, 18500) * e.measured_s, abs=0.02)
    assert e.peak >= e.p95 >= e.median and e.active_s <= e.span_s + 0.0001
    assert e.decision - e.end == pytest.approx(0.288)


def test_stationary_missing_and_clip():
    x = synth()
    ev, fr = analyze(x)
    assert outcome(ev, fr) == "IDLE" and fr[-1].speed == 0
    for invalid in (np.zeros_like(x), np.ones_like(x), synth(noise=0.1, amplitude=1e-7)):
        ev, fr = analyze(invalid)
        assert outcome(ev, fr) == "UNKNOWN"
        assert fr[-1].speed is None
    x[2 * FS :] = 1.0
    assert analyze(x)[1][-1].state == "UNKNOWN"


def test_adjacent_carrier_suppression():
    t = np.arange(FS * 3) / FS
    x = np.repeat(np.sin(2 * np.pi * 18500 * t[:, None]), 4, axis=1)
    y = down(x[: HOP + 144])
    assert np.max(abs(y[:, :, 1])) < 0.002
    assert np.max(abs(OFFSETS)) < 250
    assert outcome(*analyze(x)) == "UNKNOWN"


def test_chunk_invariance_and_close_gestures():
    x = synth([(2.0, 0.58, 40, -34), (3.05, 0.6, -42, 40)])
    expected, _ = analyze(x)
    eng = Engine()
    parts = []
    i = 0
    while i < len(x):
        block = x[i : i + (i % 4096) + 321]
        parts.extend(eng.feed(block, i)[0])
        i += len(block)
    parts += eng.finish()
    assert [e.id for e in parts] == [1, 2]
    assert [e.row() for e in parts] == [e.row() for e in expected]
    assert not eng.finish()


def test_gap_ends_incomplete_event():
    x = synth([(2, 2, 50, 50)])
    engine = Engine()
    engine.feed(x[: 3 * FS])
    ev, _ = engine.feed(x[3 * FS + 1000 :], 3 * FS + 1000)
    assert engine.gaps == 1 and engine.lost == 1000
    assert ev[0].label == "UNKNOWN" and ev[0].displacement is None
    with pytest.raises(ValueError):
        engine.feed(x, 1)


def test_eof_sign_change_and_duration_limit():
    x = synth([(2, 1, 35, 35), (3, 1, -35, -35)], seconds=3.7)
    ev, fr = analyze(x)
    assert ev[-1].reason == "truncated"
    assert any(f.shifts[0] < 0 for f in fr) and any(f.shifts[0] > 0 for f in fr)
    ev, _ = analyze(synth([(2, 5, 31, 31)], seconds=8))
    assert ev[0].reason == "duration limit" and ev[0].label == "UNKNOWN"


def test_local_geometry():
    s = [[-0.1, 0, 0], [0.1, 0, 0]]
    m = [[0.0, 0, 0]] * 2
    f = np.array([18500, 19000])
    p = np.array([0, 0.2, 0])
    A = -f[:, None] / 343 * ((p - s) / np.sqrt(0.05) + (p - m) / 0.2)[:, :2]
    b = A @ [0.2, -0.1]
    v = velocity(s, m, p, f, b, [1, 1])
    assert np.allclose([v["vx"], v["vy"]], [0.2, -0.1])
    with pytest.raises(ValueError):
        velocity(m, m, p, f, b, [1, 1])
    with pytest.raises(ValueError):
        velocity(s + s, m + m, p, list(f) * 2, [1, 2, 50, 70], [1] * 4)
