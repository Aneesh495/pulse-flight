"""Exercise real rejection of structurally valid, rehashed mutations."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from evidence import ROOT, manifest, write


def mut_field(path, name, value):
    data = json.loads(path.read_text())
    data[name] = value
    write(path, data)


def mutate_trace(path):
    data = path.read_bytes()
    path.write_bytes(bytes([97 - data[0]]) + data[1:])


def remove_row(path):
    path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")


def main(source):
    checks = (
        ("source", "run.json", lambda p: mut_field(p, "source", "0" * 40), True, "source identity mismatch"),
        ("input", "trace-0.json", lambda p: mut_field(p, "mode", "collect"), True, "frozen input mismatch"),
        ("count", "arena.jsonl", remove_row, True, "arena denominator mismatch"),
        ("replay", "actions-0.txt", mutate_trace, True, "controller action mismatch"),
        ("state", "trace-0.json", lambda p: mut_field(p, "y", 329), True, "scalar replay outcome mismatch"),
        ("corrupt", "actions-0.txt", mutate_trace, False, "checksum mismatch"),
        ("missing", "trace-0.json", Path.unlink, False, "file set mismatch"),
    )
    with TemporaryDirectory(prefix="negative-", dir=source.parent) as temp:
        for label, filename, mutation, rehash, reason in checks:
            directory = Path(temp) / label
            shutil.copytree(source, directory)
            mutation(directory / filename)
            if rehash:
                manifest(directory)
            result = subprocess.run([sys.executable, ROOT / "tools/evidence.py", "verify", directory],
                                    text=True, capture_output=True, timeout=20)
            if result.returncode != 1 or reason not in result.stderr:
                raise RuntimeError(f"{label}: expected {reason!r}, got {result.stderr!r}")
            print(f"{label}: {result.stderr.strip()}")


def cli(argv):
    parser = argparse.ArgumentParser(description="Check that rehashed mutations of an evidence bundle are rejected.")
    parser.add_argument("bundle", type=Path, help="pilot evidence bundle written by tools/evidence.py")
    args = parser.parse_args(argv)
    source = args.bundle.resolve()
    if not source.is_dir():
        print(f"negative: evidence bundle not found: {args.bundle}", file=sys.stderr)
        return 1
    if not (source / "run.json").is_file():
        print(f"negative: {args.bundle} is not an evidence bundle (no run.json)", file=sys.stderr)
        return 1
    try:
        main(source)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f"negative: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
