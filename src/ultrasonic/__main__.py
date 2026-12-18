import argparse
from pathlib import Path


def main():
    p = argparse.ArgumentParser(prog="studio")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("train")
    sub.add_parser("benchmark")
    sub.add_parser("devices")
    sub.add_parser("score").add_argument("folder", type=Path)
    sub.add_parser("gui")
    r = sub.add_parser("replay")
    r.add_argument("file", type=Path, nargs="?")
    r.add_argument("--model")
    r.add_argument("--export", type=Path)
    c = sub.add_parser("collect")
    c.add_argument("--input", type=int, required=True)
    c.add_argument("--output", type=int, required=True)
    c.add_argument("--amplitude", type=float, default=0.035)
    c.add_argument("--trials", type=int, choices=[5, 8, 50], default=5)
    c.add_argument("--resume")
    c.add_argument("--seed", type=int, default=42)
    c.add_argument("--model")
    a = p.parse_args()
    if a.command == "train":
        from .train import train

        train(True)
    elif a.command == "benchmark":
        from .benchmark import benchmark

        benchmark()
    elif a.command == "devices":
        from .audio import devices

        for d in devices():
            print(d)
    elif a.command == "score":
        from .study import evaluate

        print(evaluate(a.folder)["overall"])
    elif a.command == "collect":
        from .collect import cli

        cli(a)
    elif a.command == "replay":
        from .replay import export, replay

        ev, fr, info = replay(a.file, a.model)
        print(info)
        for e in ev:
            print(e.row())
        if a.export:
            export(a.export, ev, fr, info)
    else:
        from .app import launch

        launch()


if __name__ == "__main__":
    main()
