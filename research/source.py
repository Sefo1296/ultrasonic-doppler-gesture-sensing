"""Fetch a fixed, small CC BY 4.0 subset of ISAC-Gesture-Demo. No local data sent."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote
import time
from collections import defaultdict

SHA = "a7dbbffa7856ecb862eb669839988d631df058cd"
REPO = "ISAC-GROUP/ISAC-Gesture-Demo"
ROOT = Path(".local/isac")


def download(item):
    path, expected = item
    file = ROOT / (path.split("/")[1] + "_" + Path(path).name)
    for attempt in range(4):
        try:
            if file.is_file():
                data = file.read_bytes()
            else:
                url = f"https://raw.githubusercontent.com/{REPO}/{SHA}/{quote(path)}"
                with urlopen(url, timeout=20) as response:
                    data = response.read(300000)
            if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != expected:
                raise ValueError(path)
            if not file.exists():
                file.write_bytes(data)
            return dict(path=path, sha256=hashlib.sha256(data).hexdigest(), file=file.name)
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    with urlopen(
        f"https://api.github.com/repos/{REPO}/git/trees/{SHA}?recursive=1", timeout=30
    ) as response:
        tree = json.load(response)["tree"]
    counts = defaultdict(int)
    items = []
    for obj in sorted(tree, key=lambda x: x["path"]):
        path = obj["path"]
        if path.startswith("digits/") and path.endswith(".png") and "-sss-" in path:
            key = (path.split("/")[1], Path(path).name.split("-")[0])
            if counts[key] < 6:
                items.append((path, obj["sha"]))
                counts[key] += 1
    with ThreadPoolExecutor(5) as pool:
        records = list(pool.map(download, items))
    (ROOT / "manifest.json").write_text(json.dumps(records, indent=2))
    print(len(records), "source PNGs")
