"""Run semantic negative controls against an existing short real timing bundle."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from evidence import ROOT, demand, manifest, write
from soaks import RECORD, WINDOW


def change_json(path, update):
    document = json.loads(path.read_text())
    update(document)
    write(path, document)


def change_tick(path, update, index=32):
    data = bytearray(path.read_bytes())
    offset = index * RECORD.size
    RECORD.pack_into(data, offset, *update(*RECORD.unpack_from(data, offset)))
    path.write_bytes(data)


def remove_tick(path):
    with path.open("r+b") as stream:
        stream.truncate(path.stat().st_size - RECORD.size)


def verify(path):
    return subprocess.run([sys.executable, ROOT / "tools/soaks.py", "verify", path],
                          text=True, capture_output=True, timeout=25)


def exercise(source):
    demand(json.loads((source / "run.json").read_text())["profile"] == "pilot",
           "negative controls use a short measured pilot")
    baseline = verify(source)
    demand(baseline.returncode == 0, f"timing negative-control baseline failed: {baseline.stderr.strip()}")
    cases = (
        ("paused", "run.json", lambda path: change_json(path, lambda row: row["lifecycle"].update(pause=1)),
         "segmented execution"),
        ("applied-pulse", "avoid.bin", lambda path: change_tick(path, lambda mono, wall, action: (mono, wall, 1 - action)),
         "timed controller mismatch"),
        ("single-step-stall", "avoid.bin", lambda path: change_tick(
            path, lambda mono, wall, action: (mono + 2 * WINDOW, wall + 2 * WINDOW, action)),
         "timing gap or reversed clock"),
        ("wall-clock-jump", "avoid.bin", lambda path: change_tick(
            path, lambda mono, wall, action: (mono, wall + 10_000_000, action)),
         "wall clock discontinuity"),
        ("truncated-timing", "avoid.bin", remove_tick, "incomplete timing or control trace"),
        ("fabricated-end", "avoid.json", lambda path: change_json(
            path, lambda row: row.update(monotonic_end_ns=row["monotonic_end_ns"] + 1)),
         "end clock mismatch"),
    )
    results = []
    with TemporaryDirectory(prefix="timing-negative-", dir=source.parent) as tmp:
        for name, member, mutate, expected in cases:
            variant = Path(tmp) / name
            shutil.copytree(source, variant)
            mutate(variant / member)
            manifest(variant)
            result = verify(variant)
            demand(result.returncode == 1 and expected in result.stderr,
                   f"{name}: expected {expected!r}, received {result.stderr.strip()!r}")
            results.append({"case": name, "mutated_member": member, "manifest_recomputed": True,
                            "exit_code": result.returncode, "verifier_message": result.stderr.strip()})
    return {"source": json.loads(baseline.stdout)["source"], "baseline": "verified", "rejections": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    try:
        print(json.dumps(exercise(parser.parse_args().pilot.resolve()), sort_keys=True))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Timing negative controls failed: {exc}")
