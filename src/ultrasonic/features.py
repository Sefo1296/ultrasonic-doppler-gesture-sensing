"""Column order and masks follow the approved Colab notebook."""

import numpy as np
from scipy.io import wavfile
from scipy.signal import stft

from . import FS, TONES
from .data import normalize

EPS = 1e-15
SCHEMAS = {"legacy68": (0, 1), "weak68": (2, 3), "multi136": (0, 1, 2, 3), "motion80": (0, 1, 2, 3)}


def features(audio, sr=FS, schema="legacy68"):
    channels = SCHEMAS[schema]
    x = normalize(audio, sr, max(channels) + 1, 10240)
    out = {}
    for ch in channels:
        f, _, z = stft(
            x[:, ch], fs=sr, window="hann", nperseg=8192, noverlap=6144, boundary=None, padded=False
        )
        power = np.abs(z) ** 2
        for carrier in TONES:
            d = f - carrier
            p = power[(d >= 12) & (d <= 150)].sum(0)
            n = power[(d <= -12) & (d >= -150)].sum(0)
            c = power[abs(d) <= 12].sum(0)
            if schema == "motion80":
                # Relative energy and direction across the whole event and its thirds.
                # Normalize per channel so the quiet microphones retain their own evidence.
                key = f"ch{ch + 1}_f{carrier}_"
                total = p + n
                contrast = (p - n) / (total + EPS)
                strength = np.log10((total + EPS) / (c + EPS))
                out[key + "contrast"] = float((p - n).sum() / (total.sum() + EPS))
                out[key + "variability"] = float(np.std(contrast))
                out[key + "activity_peak"] = float(np.percentile(strength, 90))
                out[key + "activity_span"] = float(np.ptp(strength))
                for i, indices in enumerate(np.array_split(np.arange(len(total)), 3)):
                    out[key + f"direction_{i}"] = float(
                        (p[indices] - n[indices]).sum() / (total[indices].sum() + EPS)
                    )
                    out[key + f"activity_{i}"] = (
                        float(strength[indices].mean()) if len(indices) else 0.0
                    )
                continue
            b = np.log10((p + EPS) / (n + EPS))
            a = np.log10((p + n + EPS) / (c + EPS))
            pos = np.log10((p + EPS) / (c + EPS))
            neg = np.log10((n + EPS) / (c + EPS))
            k = f"ch{ch + 1}_f{carrier}_"
            for name, v in (("balance", b), ("activity", a)):
                vals = (np.mean(v), np.std(v), np.median(v), *np.percentile(v, [10, 90]))
                for suffix, value in zip(
                    ("mean", "std", "median", "p10", "p90"), vals, strict=False
                ):
                    out[k + name + "_" + suffix] = float(value)
            mid = max(1, len(b) // 2)
            out.update(
                {
                    k + "pos_p90": np.percentile(pos, 90),
                    k + "neg_p90": np.percentile(neg, 90),
                    k + "pos_median": np.median(pos),
                    k + "neg_median": np.median(neg),
                    k + "fraction_pos": np.mean(b > 0),
                    k + "balance_first_half": np.mean(b[:mid]),
                    k + "balance_second_half": np.mean(b[mid:]),
                }
            )
    return out


def extract_legacy68(audio, sr=FS):
    return features(audio, sr)


def from_wav(path):
    sr, audio = wavfile.read(path)
    return extract_legacy68(audio, sr)
