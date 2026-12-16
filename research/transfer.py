"""Pilot only. Transfer an image representation, never source labels or physical units."""

from pathlib import Path
import sys
import json
import time
import numpy as np
from PIL import Image
from scipy.signal import stft
import torch
from torch import nn
from sklearn.model_selection import LeaveOneGroupOut

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ultrasonic import CLASSES, TONES, RUNS, FS
from ultrasonic.data import records, sha, table, dump
from ultrasonic.train import summary
from source import ROOT, SHA

torch.set_num_threads(2)
torch.use_deterministic_algorithms(True)
OUT = RUNS / "transfer"


def patch(x):
    image = Image.fromarray(x.astype("float32")).resize((40, 40), Image.Resampling.BILINEAR)
    a = np.array(image)
    return (a - a.mean()) / (a.std() + 1e-6)


def target(x):
    # A sample is one recording. Shared encoder, eight ordered views per sample.
    z = []
    for ch in x.T:
        freq, _, s = stft(ch, FS, nperseg=8192, noverlap=6144, boundary=None, padded=False)
        for f in TONES:
            band = np.abs(s[abs(freq - f) < 180])[::-1]
            db = 20 * np.log10(1e-10 + band)
            z.append(patch(np.clip(db - np.median(db, axis=1, keepdims=True), -12, 35)))
    return np.stack(z)


def encoder():
    return nn.Sequential(
        nn.Conv2d(1, 8, 5, padding=2),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(8, 16, 3, padding=1),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(16, 16, 3, padding=1),
        nn.ReLU(),
        nn.AdaptiveAvgPool2d((3, 3)),
        nn.Flatten(),
    )


def fit(net, x, y, epochs, batch, lr):
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=0.01)
    for _ in range(epochs):
        for i in torch.randperm(len(x)).split(batch):
            opt.zero_grad()
            loss = nn.functional.cross_entropy(net(x[i]), y[i])
            loss.backward()
            opt.step()
    net.eval()


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "manifest.json").read_text())
    images, digits, people = [], [], []
    seen = set()
    for row in manifest:
        file = ROOT / row["file"]
        digest = sha(file.read_bytes())
        if digest != row["sha256"]:
            raise ValueError("Source changed")
        if digest in seen:
            continue
        seen.add(digest)
        images.append(patch(np.array(Image.open(file).convert("L"))))
        digits.append(int(row["path"].split("/")[1]))
        people.append(file.name.split("_")[1].split("-")[0])
    test = np.isin(people, ["p9", "p10"])
    x = torch.tensor(np.stack(images))[:, None]
    y = torch.tensor(digits)
    torch.manual_seed(42)
    enc = encoder()
    net = nn.Sequential(enc, nn.Linear(144, 10))
    fit(net, x[~test], y[~test], 20, 32, 0.003)
    with torch.no_grad():
        n = int((net(x[test]).argmax(1) == y[test]).sum())
    results = dict(
        source_commit=SHA,
        manifest_sha=sha((ROOT / "manifest.json").read_bytes()),
        train=int(sum(~test)),
        test=int(sum(test)),
        correct=n,
        torch=torch.__version__,
        source_test_users=["p9", "p10"],
        runs={},
    )
    np.savez(
        OUT / "encoder.npz",
        **{k: v.detach().numpy() for k, v in enc.state_dict().items()},
    )
    print(results, flush=True)
    samples = list(records())
    X = torch.tensor(np.stack([target(a) for _, a, _ in samples]))
    Y = torch.tensor([CLASSES.index(m["label"]) for m, _, _ in samples])
    group = [m["session"] for m, _, _ in samples]
    rows = [dict(session=m["session"], file=m["file"], actual=m["label"]) for m, _, _ in samples]
    guided = [(m, x) for m, x, _ in records(True) if m["role"] == "main"]
    if set(m["pcm"] for m, x in guided).intersection(m["pcm"] for m, x, _ in samples):
        raise ValueError("Cross-domain duplicate")
    X_dev = torch.tensor(
        np.stack([target(x[m["go"] - FS // 2 : m["go"] + FS * 3]) for m, x in guided])
    )
    dev_rows = [dict(trial=m["trial"], actual=m["label"]) for m, _ in guided]
    results["guided"] = {}
    for seed in [17, 42, 73]:
        for transfer in [False, True]:
            name = ("transfer" if transfer else "scratch") + str(seed)
            elapsed = []
            folds = list(LeaveOneGroupOut().split(X, Y, group))
            for tr, te in folds + [(np.arange(len(Y)), None)]:
                torch.manual_seed(seed)
                local = encoder()
                if transfer:
                    local.load_state_dict(enc.state_dict())
                model = nn.Sequential(
                    nn.Unflatten(1, (8, 1)),
                    nn.Flatten(0, 1),
                    local,
                    nn.Unflatten(0, (-1, 8)),
                    nn.Flatten(),
                    nn.LayerNorm(8 * 144),
                    nn.Dropout(0.25),
                    nn.Linear(8 * 144, 5),
                )
                fit(model, X[tr], Y[tr], 25, 10, 0.001)
                with torch.no_grad():
                    if te is None:
                        p = model(X_dev).argmax(1)
                        for r, yhat in zip(dev_rows, p, strict=False):
                            r[name] = CLASSES[int(yhat)]
                        results["guided"][name] = summary(
                            [r["actual"] for r in dev_rows], [r[name] for r in dev_rows]
                        )
                        np.savez(
                            OUT / (name + ".npz"),
                            **{k: v.detach().numpy() for k, v in model.state_dict().items()},
                        )
                        print(
                            name,
                            "guided",
                            results["guided"][name]["correct"],
                            flush=True,
                        )
                        continue
                    for i in te:
                        t = time.perf_counter()
                        rows[i][name] = CLASSES[int(model(X[i : i + 1]).argmax(1)[0])]
                        elapsed.append(1000 * (time.perf_counter() - t))
            metrics = summary([r["actual"] for r in rows], [r[name] for r in rows])
            metrics.update(
                median_ms=float(np.median(elapsed)),
                p95_ms=float(np.percentile(elapsed, 95)),
            )
            results["runs"][name] = metrics
            print(name, metrics["correct"], flush=True)
    results["sha256"] = {f.name: sha(f.read_bytes()) for f in OUT.glob("*.npz")}
    results["code_sha256"] = sha(Path(__file__).read_bytes())
    results["training_hash"] = sha(json.dumps([m for m, _, _ in samples], sort_keys=True).encode())
    table(OUT / "guided.csv", dev_rows)
    dump(OUT / "metrics.json", results)
    table(OUT / "predictions.csv", rows)


if __name__ == "__main__":
    run()
