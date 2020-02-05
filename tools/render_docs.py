"""Render the twelve versioned architecture diagrams with Graphviz."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/docs")
    args = parser.parse_args()
    sources = sorted((ROOT / "docs/figures").glob("*.dot"))
    if len(sources) != 12:
        raise ValueError("expected twelve editable architecture diagrams")
    args.output.mkdir(parents=True, exist_ok=True)
    subprocess.run(["dot", "-V"], check=True)
    for source in sources:
        subprocess.run(["dot", "-Tsvg", source, "-o", args.output / (source.stem + ".svg")], check=True)


if __name__ == "__main__":
    main()
