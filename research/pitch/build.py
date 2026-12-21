"""Assemble the self-contained pitch from the public Studio exhibits. No dependencies."""

import json
import re
from base64 import b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[1] / "docs"
TARGET = DOCS / "Doppler Studio - Pitch.html"


def read(file):
    return file.read_text(encoding="utf8")


def image(file):
    mime = "svg+xml" if file.suffix == ".svg" else "png"
    return (
        "data:image/" + mime + ";base64," + b64encode(file.read_bytes()).decode("ascii")
    )


def build():
    # Reuse the original Studio illustration, speaker rings and keyboard.
    art = read(DOCS / "index.html").split('<svg id="stage"', 1)[1].split("</svg>", 1)[0]
    art = '<svg id="stage"' + art + "</svg>"
    art = re.sub(
        '<desc id="scene-description">.*?</desc>',
        '<desc id="scene-description">Two speakers illuminate a moving hand with sound.</desc>',
        art,
    )
    init = read(DOCS / "site/studio.js").split("wave(slide);", 1)[0]
    assert "function wave(" in init and "palmMove" in art
    replay = json.loads(read(DOCS / "final_replay.json"))
    counts = {}
    for condition, expected in [("guided", [20, 24]), ("uncued", [18, 22])]:
        scores = replay[condition]
        counts[condition] = [scores[k]["correct"] for k in ("signal", "assisted")]
        assert counts[condition] == expected and scores["matches"]["assisted_only"] == 4
        assert all(scores[k]["n"] == 27 for k in ("signal", "assisted"))
    content = read(HERE / "scenes.html")
    variables = {
        "art": art,
        "init": init + "\nwave(0);",
        "style": read(HERE / "pitch.css"),
        "script": read(HERE / "pitch.js"),
        "mark": image(DOCS / "site/mark.svg"),
        "qr": image(DOCS / "site/share.svg"),
        "scores": json.dumps(counts),
        **{k: image(DOCS / f"screens/v1.5.1/{k}.png") for k in ("monitor", "guided")},
    }
    for key, value in variables.items():
        token = "@@" + key + "@@"
        assert token in content, key
        content = content.replace(token, value)
    assert (
        "@@" not in content
        and content.count("<aside>") == content.count("<section ") == 13
    )
    TARGET.write_text(content, encoding="utf8", newline="\n")
    print(TARGET, len(content))


if __name__ == "__main__":
    build()
