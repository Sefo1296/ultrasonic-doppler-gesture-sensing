import numpy as np
import pytest
import sounddevice as sd

from ultrasonic import audio, collect
from ultrasonic.dsp import FS
from ultrasonic.spectral import HOP


def test_callback(monkeypatch):
    monkeypatch.setattr(audio, "check", lambda *a: {})
    d = audio.Duplex(1, 2, 0.03)
    inp, out = np.zeros((HOP, 4)), np.zeros((HOP, 2))
    d.callback(inp, out, HOP, None, None)
    assert np.max(abs(out)) <= 0.03001 and np.allclose(out[0], 0)
    for _ in range(18):
        d.callback(inp, out, HOP, None, None)
    assert d.drops == 3 * HOP
    assert np.allclose(
        out, np.sin(2 * np.pi * np.outer(np.arange(HOP), [18500, 19000]) / FS) * 0.03, atol=1e-7
    )
    d.closing.set()
    with pytest.raises(sd.CallbackStop):
        d.callback(inp, out, HOP, None, None)
    assert np.allclose(out[-1], 0)
    with pytest.raises(sd.CallbackAbort):
        d.callback(inp, out, 10, None, None)


def test_open_failure(monkeypatch):
    monkeypatch.setattr(audio, "check", lambda *a: {})

    def unavailable(*args, **kw):
        raise RuntimeError("Device disconnected")

    monkeypatch.setattr(audio.sd, "Stream", unavailable)
    with pytest.raises(RuntimeError, match="disconnected"):
        with audio.Duplex(1, 2):
            pass


def test_protocol(tmp_path):
    from collections import Counter

    rows = collect.plan(50)
    assert set(Counter(r["expected"] for r in rows).values()) == {10}
    assert rows == collect.plan(50) and rows != collect.plan(50, 1)
    import json

    (tmp_path / "config.json").write_text(json.dumps({"plan": rows}))
    assert collect.next_trial(tmp_path)[0] == 1
    collect.decision(tmp_path, dict(trial=1), "repeat")
    assert collect.next_trial(tmp_path)[0] == 1
    collect.decision(tmp_path, dict(trial=1), "accept", 15, 0.5)
    assert collect.next_trial(tmp_path)[0] == 2
    with pytest.raises(ValueError):
        collect.take(tmp_path, "", (), None, None, None)


def test_guided_capture_and_reference_separation(tmp_path, monkeypatch):
    import json
    import threading

    from ultrasonic.data import table
    from ultrasonic.study import evaluate
    from ultrasonic.synthetic import synth

    monkeypatch.setattr(collect, "ROOT", tmp_path)
    settings = (9, 8, 0.03)
    folder = collect.new_session(5, settings, None)
    plan = json.loads((folder / "config.json").read_text())["plan"]
    x = synth([(4.1, 0.7, -32, 35)], seconds=8)

    class Fake:
        def __init__(self, *_):
            self.i = self.drops = self.warnings = 0
            self.profile = {}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def get(self):
            i = self.i
            self.i += HOP
            return i, x[i : i + HOP], False

    monkeypatch.setattr(collect, "Duplex", Fake)
    import ultrasonic.study as study

    monkeypatch.setattr(study, "RUNS", tmp_path)
    cues = []
    for j in range(2):
        row = collect.take(folder, "RIGHT", settings, None, cues.append, threading.Event())
        assert row["prediction"] == "RIGHT" and row["go_sample"] >= 3 * FS
        assert row["expected"] == plan[0]["expected"]
        assert (folder / row["file"]).exists()
        collect.decision(folder, row, "repeat" if j == 0 else "accept")
    assert len(list(folder.glob("*.wav"))) == 2
    assert cues[1:4] == ["3", "2", "1"] and cues[4].startswith("GO") and cues[5] == "STOP"
    assert evaluate(folder)["overall"]["projection_vs_path_mps"] is None
    if row["expected"] != "IDLE":
        table(
            folder / "references.csv",
            [
                dict(
                    file=row["file"], path_mps=0.4, radial_speed_mps=0.2, radial_displacement_m=0.12
                )
            ],
        )
        result = evaluate(folder)["overall"]
        assert result["radial_mps"]["n"] == 1 and result["displacement_m"]["n"] == 1


def test_live_missing_data_stops(monkeypatch):
    import queue

    monkeypatch.setattr(audio, "check", lambda *a: {})
    d = audio.Duplex(1, 2, 0.03)

    def disconnected(timeout):
        raise queue.Empty()

    d.blocks.get = disconnected
    with pytest.raises(RuntimeError, match="No audio received"):
        d.get()


def test_diagnostic_capture_keeps_prompt_out_of_predictor(monkeypatch, tmp_path):
    from ultrasonic.synthetic import synth
    import threading
    import json
    import ultrasonic.study as study
    from scipy.io import wavfile

    monkeypatch.setattr(collect, "ROOT", tmp_path)
    monkeypatch.setattr(study, "RUNS", tmp_path)
    settings = (9, 8, 0.035)
    folder = collect.new_session(8, settings, None)
    plan = json.loads((folder / "config.json").read_text())["plan"]
    assert [r["expected"] for r in plan] == [
        "LEFT",
        "RIGHT",
        "TOWARD",
        "AWAY",
        "RIGHT",
        "LEFT",
        "TOWARD",
        "AWAY",
    ]
    x = synth([(4.4, 3, 5.4, 5.54)], seconds=10)

    class Fake:
        def __init__(self, *_):
            self.i = self.drops = self.warnings = 0
            self.profile = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self):
            i = self.i
            self.i += HOP
            return i, x[i : i + HOP], False

    monkeypatch.setattr(collect, "Duplex", Fake)
    row = collect.take(folder, "LEFT", settings, None, lambda text: None, threading.Event())
    assert row["expected"] == "LEFT" and row["prediction"] == "TOWARD"
    assert len(wavfile.read(folder / row["file"])[1]) == 8.5 * FS
    collect.decision(folder, row, "accept")
    result = study.evaluate(folder)
    assert result["purpose"] == "development" and result["overall"]["correct"] == 0
    assert (tmp_path / "diagnostics" / folder.name / "metrics.json").is_file()
    assert not (tmp_path / "prospective").exists()
