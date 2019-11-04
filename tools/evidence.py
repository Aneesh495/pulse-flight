"""Generate or independently verify frozen native workload bundles."""
import argparse
from contextlib import contextmanager
from hashlib import file_digest
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import mkdtemp
import time
from uuid import uuid4

from rules import Config, MODES, OUTCOME, Replay, mix

ROOT = Path(__file__).resolve().parents[1]
WORKLOADS = {"pilot": (36, 384), "arena": (12000, 960), "demo": (0, 3840)}
KEYS = ("seed", "gravity", "gap", "scroll", "mode", "sensor")
LIMIT = 64 * 1024 * 1024
SCHEMA = "pulse-evidence-1"


def demand(predicate, reason):
    if not predicate:
        raise ValueError(reason)


def git(*arguments):
    return subprocess.check_output(["git", "-C", ROOT, *arguments], text=True).strip()


def hashfile(path, limit=LIMIT):
    demand(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit,
           f"invalid file size or kind: {path.name}")
    with path.open("rb") as stream:
        return file_digest(stream, 'sha256').hexdigest()


def write(path, document):
    path.write_text(json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n")


@contextmanager
def staged(destination):
    destination = destination.resolve()
    demand(not destination.exists(), f"output exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(mkdtemp(prefix=f".{destination.name}.", dir=destination.parent))
    try:
        yield stage
        stage.rename(destination)
    except BaseException:
        failed = destination.with_name(f"{destination.name}.failed-{uuid4().hex[:8]}")
        stage.rename(failed)
        print(f"Saved failed attempt {failed}", file=sys.stderr)
        raise


def manifest(directory):
    files = {p.name: hashfile(p) for p in sorted(directory.iterdir()) if p.name != "manifest.json"}
    write(directory / "manifest.json", files)


def checked_files(directory):
    manifest_path = directory / "manifest.json"
    hashfile(manifest_path, 8192)
    files = json.loads(manifest_path.read_text())
    demand(isinstance(files, dict) and len(files) < 24, "manifest shape")
    demand(set(files) == {p.name for p in directory.iterdir() if p.name != "manifest.json"},
           "bundle file set mismatch")
    for name, digest in files.items():
        demand(name == Path(name).name and hashfile(directory / name) == digest,
               f"checksum mismatch: {name}")
    return set(files)


def workload(index, count):
    shifted = index >= count // 2
    baseline = Config(index, 2, 114, 7, MODES[index % 3], ("exact", "delayed")[(index // 3) % 2])
    if not shifted:
        return baseline
    return Config(mix(index ^ 0x40C2D135), 3, 110 + index % 19,
                  6 + (index // 3) % 3, baseline.mode, baseline.sensor)


def native_args(cfg, ticks, method="run"):
    return [method, str(cfg.seed), str(ticks), str(cfg.gravity), str(cfg.gap),
            str(cfg.scroll), cfg.mode, cfg.sensor]


def invoke(executable, args, output, errors):
    with output.open("wb") as stdout, errors.open("ab") as stderr:
        return subprocess.run([str(executable), *args], stdout=stdout, stderr=stderr,
                              check=False, timeout=30).returncode


def cards(profile):
    if profile == "demo":
        return [(0, Config(42, 2, 110, 7, "avoid", "delayed"))]
    n, _ = WORKLOADS[profile]
    return [(i, workload(i, n)) for i in (0, 4, 8, n // 2 + 1, n - 1)]


def enter_identity(binary):
    return {
        "source": git("rev-parse", "HEAD"),
        "binary_sha256": hashfile(binary),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "started_ns": time.time_ns(),
        "run_id": uuid4().hex,
    }


def rollup(rows, count, ticks):
    cohorts = {mode: {"runs": 0, "passes": 0, "cells": 0, "deaths": 0} for mode in MODES}
    for row in rows:
        cohort = cohorts[row["mode"]]
        cohort["runs"] += 1
        cohort["passes"] += row["passes"]
        cohort["cells"] += row["cells"]
        cohort["deaths"] += row["cause"] != "alive"
    return {"attempted_runs": count, "recorded_runs": len(rows), "target_ticks": ticks * count,
            "complete_runs": sum(row["ticks"] == ticks and row["cause"] == "alive" for row in rows),
            "observed_ticks": sum(row["ticks"] for row in rows), "cohorts": cohorts}


def parse_rows(path, max_rows):
    rows = []
    with path.open() as stream:
        for line in stream:
            demand(len(rows) < max_rows and len(line) <= 2048, "too many or oversized arena records")
            rows.append(json.loads(line))
    return rows


def generate(profile, executable, destination):
    demand(not git("status", "--porcelain", "--untracked-files=no"), "tracked source changes must be committed")
    n, ticks = WORKLOADS[profile]
    with staged(destination) as stage:
        started = time.monotonic_ns()
        identity = enter_identity(executable)
        errors = stage / "stderr.log"
        exit_codes = {}
        if n:
            exit_codes["arena"] = invoke(executable, ["arena", str(n), str(ticks)],
                                         stage / "arena.jsonl", errors)
        for i, cfg in cards(profile):
            actions = stage / f"actions-{i}.txt"
            result = stage / f"trace-{i}.json"
            exit_codes[str(i)] = invoke(executable, [*native_args(cfg, ticks), str(actions)], result, errors)
            if profile == "demo":
                write(stage / "demo.json", {
                    "schema": "pulse-replay-1", "actions": actions.read_text(),
                    "config": {k: getattr(cfg, k) for k in KEYS}, "outcome": json.loads(result.read_text()),
                    "source": identity["source"], "segmented": False,
                })
        source_summary = rollup(parse_rows(stage / "arena.jsonl", n), n, ticks) if n else None
        write(stage / "run.json", {
            **identity, "schema": SCHEMA, "profile": profile, "elapsed_ns": time.monotonic_ns() - started,
            "exit_codes": exit_codes, "summary": source_summary,
        })
        manifest(stage)
    return destination


def validate_result(row, cfg, ticks, actions=None):
    demand({k: row[k] for k in KEYS} == {k: getattr(cfg, k) for k in KEYS}
           and row["requested"] == ticks, "frozen input mismatch")
    demand(row["io_ok"] is True and all(row[key] == 0 for key in
           ("monotonic_start_ns", "monotonic_end_ns", "wall_start_ns", "wall_end_ns",
            "overruns", "max_late_ns")), "invalid unpaced run metadata")
    replay = Replay(cfg)
    expected = replay.run(ticks, actions)
    demand(expected == {k: row[k] for k in OUTCOME}, "scalar replay outcome mismatch")
    demand(row["ticks"] == ticks and row["cause"] == "alive" and row["passes"] > 0,
           "completion or progress gate failed")
    if cfg.mode == "collect":
        demand(row["cells"] == row["passes"], "collection gate failed")
    else:
        demand(row["cells"] == 0, "unexpected cell contact")


def verify(directory, expected_source=None):
    observed = checked_files(directory)
    record = json.loads((directory / "run.json").read_text())
    profile = record["profile"]
    demand(record["schema"] == SCHEMA and profile in WORKLOADS, "unsupported run schema")
    demand(record["source"] == (expected_source or git("rev-parse", "HEAD")), "source identity mismatch")
    demand(record["elapsed_ns"] > 0 and record["started_ns"] > 0, "invalid run times")
    n, ticks = WORKLOADS[profile]
    files = {"run.json", "stderr.log", "arena.jsonl" if n else "demo.json"}
    codes = {str(i): 0 for i, _ in cards(profile)}
    if n:
        codes["arena"] = 0
    demand(record["exit_codes"] == codes, "process exit gate failed")
    for i, cfg in cards(profile):
        action_name, trace_name = f"actions-{i}.txt", f"trace-{i}.json"
        files |= {action_name, trace_name}
        action = (directory / action_name).read_bytes()
        demand(len(action) == ticks and set(action) <= {48, 49}, "invalid action trace shape")
        row = json.loads((directory / trace_name).read_text())
        validate_result(row, cfg, ticks, action)
        if not n:
            demo = json.loads((directory / "demo.json").read_text())
            demand(demo == {"schema": "pulse-replay-1", "actions": action.decode(),
                           "config": {k: row[k] for k in KEYS}, "outcome": row,
                           "source": record["source"], "segmented": False},
                   "demo source or payload mismatch")
    demand(files == observed, "missing or unexpected bundle member")
    if n:
        rows = parse_rows(directory / "arena.jsonl", n)
        demand(len(rows) == n, "arena denominator mismatch")
        demand(record["summary"] == rollup(rows, n, ticks), "arena rollup mismatch")
        for i, row in enumerate(rows):
            validate_result(row, workload(i, n), ticks)
        for i, _ in cards(profile):
            demand(rows[i] == json.loads((directory / f"trace-{i}.json").read_text()),
                   "witness does not bind to arena")
    elif record["summary"] is not None:
        raise ValueError("unexpected demo rollup")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=(*WORKLOADS, "verify"))
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    if args.profile == "verify" and len(args.paths) == 1:
        verified = verify(args.paths[0])
        print(json.dumps({"verified": verified["profile"], "source": verified["source"],
                          "summary": verified["summary"]}, sort_keys=True))
    elif args.profile in WORKLOADS and len(args.paths) == 2:
        path = generate(args.profile, args.paths[0].resolve(), args.paths[1])
        print(f"Wrote {args.profile} bundle to {path}")
    else:
        parser.error("supply executable and output, or one bundle for verify")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"Evidence rejected: {error}")
