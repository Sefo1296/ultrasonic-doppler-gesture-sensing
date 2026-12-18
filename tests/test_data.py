import json
from zipfile import ZipFile

import numpy as np
import pytest
from scipy.io import wavfile

from ultrasonic import FS, ROOT, models
from ultrasonic.data import archive, records
from ultrasonic.features import extract_legacy68, from_wav
from ultrasonic.replay import replay
from ultrasonic.synthetic import synth


def test_notebook_contract(tmp_path):
    # Independent literal calculation for two real-valued paths, including order.
    from scipy.signal import stft

    raw = (synth(seconds=0.8) * 32768).astype("int16")
    path = tmp_path / "test.wav"
    wavfile.write(path, FS, raw)
    d = extract_legacy68(raw)
    assert d == from_wav(path)
    assert len(d) == 68 and list(d)[-1] == "ch2_f19000_balance_second_half"
    for ch in (0, 1):
        f, _, z = stft(
            raw[:, ch] / 32768.0, FS, nperseg=8192, noverlap=6144, boundary=None, padded=False
        )
        for tone in (18500, 19000):
            v = f - tone
            p, n, c = [
                (np.abs(z[mask]) ** 2).sum(0) + 1e-15
                for mask in ((v >= 12) & (v <= 150), (v <= -12) & (v >= -150), abs(v) <= 12)
            ]
            b = np.log10(p / n)
            k = f"ch{ch + 1}_f{tone}"
            assert d[k + "_balance_mean"] == pytest.approx(b.mean())
            assert d[k + "_pos_p90"] == pytest.approx(np.percentile(np.log10(p / c), 90))
            assert d[k + "_balance_second_half"] == pytest.approx(np.mean(b[len(b) // 2 :]))


@pytest.mark.parametrize(
    "x,sr",
    [
        (np.zeros(50000), FS),
        (np.zeros((8192, 2)), FS),
        (np.zeros((22000, 1)), FS),
        (np.zeros((22000, 4)), 44100),
        (np.full((20000, 4), np.nan), FS),
    ],
)
def test_invalid_data(x, sr):
    with pytest.raises(ValueError):
        extract_legacy68(x, sr)


@pytest.mark.parametrize("bad", ["../bad", "D:/bad", "/abs", "a/../evil", "a/file.wav"])
def test_zip(tmp_path, bad):
    path = tmp_path / "a.zip"
    with ZipFile(path, "w") as z:
        z.writestr("a\\File.wav", b"abc")
        z.writestr(bad, b"def")
    with pytest.raises(ValueError):
        archive(path)


def test_model_tamper(tmp_path, monkeypatch):
    name = "whole_legacy68_SVM"
    (tmp_path / (name + ".json")).write_bytes(b"{}")
    (tmp_path / "manifest.json").write_text(json.dumps({"artifacts": {name: "wrong"}}))
    monkeypatch.setattr(models, "LOCAL", tmp_path)
    with pytest.raises(ValueError, match="digest"):
        models.load(name)


@pytest.mark.skipif(
    not (ROOT / "speed_direction_validation.zip").exists()
    or not (ROOT / "gesture_dataset_50_samples.zip").exists(),
    reason="Private corpora unavailable",
)
def test_corpora():
    train = {m["pcm"] for m, _, _ in records()}
    test = {m["pcm"]: m["role"] for m, _, _ in records(True)}
    assert len(train) == 50 and len(test) == 43 and not train.intersection(test)
    assert list(test.values()).count("main") == 27


@pytest.mark.skipif("event_weak68_RF" not in models.available(), reason="Fit approved model first")
def test_deployment_and_whole():
    ev, fr, info = replay(None, "event_weak68_RF")
    assert [e.label for e in ev] == ["LEFT", "RIGHT", "TOWARD", "AWAY"]
    with pytest.raises(ValueError):
        replay(None, "whole_legacy68_SVM")
    for name in models.available():
        assert models.load(name)["sample_rate_hz"] == 48000


@pytest.mark.skipif(
    not (ROOT / "speed_direction_validation.zip").exists()
    or "event_weak68_RF" not in models.available(),
    reason="Local guided archive and model needed",
)
def test_default_guided_replay():
    from ultrasonic.dsp import analyze, outcome

    model = models.load("event_weak68_RF")
    predictions = []
    for m, x, _ in records(True):
        if m["role"] == "main":
            result = outcome(*analyze(x, gate_sample=m["go"], model=model))
            predictions.append((int(m["trial"]), result, m["label"]))
    assert len(predictions) == 27
    assert [(i, p) for i, p, t in predictions if p != t] == [
        (15, "MULTIPLE"),
        (17, "MULTIPLE"),
        (23, "TOWARD"),
    ]


def test_motion_feature_contract():
    from ultrasonic.features import features

    x = synth([(0, 1, 35, -25)], seconds=1)
    a = features(x, schema="motion80")
    assert len(a) == 80 and all(np.isfinite(list(a.values())))
    assert a["ch1_f18500_contrast"] > 0.9 and a["ch1_f19000_contrast"] < -0.9
    assert list(a) == models.contract("motion80")["feature_columns"]
    assert np.isfinite(list(features(x[:10240], schema="motion80").values())).all()
