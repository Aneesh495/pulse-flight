"""Run and independently check all three paced native flight sessions."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

from evidence import ROOT, checked_files, demand, enter_identity, git, manifest, native_args, staged, write
from rules import Config, MODES, OUTCOME, RATE, Replay

DAY = 24 * 60 * 60
SECOND = 1_000_000_000
RECORD = struct.Struct("<QQB")
PROFILES = {"pilot": 512, "day": RATE * DAY}
SCHEMA = "pulse-soak-1"
WINDOW = SECOND // RATE
WALL_STEP_TOLERANCE = 5_000_000
WALL_TOTAL_TOLERANCE = 5 * SECOND
PROCESS_LIFECYCLE = dict.fromkeys(("pause", "resume", "disconnect", "restart", "restore", "revive", "reset"), 0)


def config(mode):
    return Config(42, 2, 110, 7, mode, "delayed")


def run(binary, destination, profile):
    demand(not git("status", "--porcelain", "--untracked-files=no"), "tracked changes must be committed")
    ticks = PROFILES[profile]
    identity = enter_identity(binary)
    with staged(destination) as stage:
        children = {}
        try:
            for mode in MODES:
                trace = stage / f"{mode}.bin"
                with (stage / f"{mode}.json").open("wb") as stdout, (stage / f"{mode}.log").open("wb") as stderr:
                    args = native_args(config(mode), ticks, "soak")
                    children[mode] = subprocess.Popen([str(binary), *args, str(trace)],
                                                      stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
            print(json.dumps({"recording": str(stage), "source": identity["source"],
                              "workers": {mode: p.pid for mode, p in children.items()},
                              "ticks_per_worker": ticks}), flush=True)
            watchdog = time.monotonic() + ticks / RATE + 30
            codes = {mode: p.wait(timeout=max(.01, watchdog - time.monotonic()))
                     for mode, p in children.items()}
        finally:
            for mode, process in children.items():
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        write(stage / "run.json", {**identity, "schema": SCHEMA, "profile": profile,
                                   "ticks_each": ticks, "controllers": {
                                       mode: asdict(config(mode)) for mode in MODES
                                   }, "exit_codes": codes, "lifecycle": PROCESS_LIFECYCLE})
        manifest(stage)
    return destination


def verify_trace(path, original, cfg, ticks):
    demand({k: original[k] for k in asdict(cfg)} == asdict(cfg)
           and original["requested"] == ticks, "wrong certified input")
    demand(path.stat().st_size == ticks * RECORD.size, "incomplete timing or control trace")
    min_elapsed = ticks * SECOND // RATE
    start_mono, start_wall = original["monotonic_start_ns"], original["wall_start_ns"]
    demand(start_mono > 0 and start_wall > 0, "missing start clock")
    replay = Replay(cfg)
    previous_mono, previous_wall = start_mono, start_wall
    max_late = 0
    missed = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(RECORD.size * 8192), b""):
            for mono, wall, action in RECORD.iter_unpack(block):
                target = start_mono + (replay.tick + 1) * SECOND // RATE
                late = mono - target
                gap = mono - previous_mono
                demand(late >= 0 and 0 < gap < 2 * WINDOW, "timing gap or reversed clock")
                demand(abs((wall - previous_wall) - gap) < WALL_STEP_TOLERANCE,
                       "wall clock discontinuity")
                max_late = max(max_late, late)
                missed += late >= WINDOW
                previous_mono, previous_wall = mono, wall
                demand(action == replay.expected_action(), f"timed controller mismatch at tick {replay.tick}")
                replay.advance(action)
                demand(not replay.cause, f"terminal event at tick {replay.tick}")
    elapsed = previous_mono - start_mono
    demand(abs((previous_wall - start_wall) - elapsed) < WALL_TOTAL_TOLERANCE, "wall elapsed mismatch")
    demand(elapsed >= min_elapsed and max_late == original["max_late_ns"], "duration or latency claim mismatch")
    demand(original["monotonic_end_ns"] == previous_mono and original["wall_end_ns"] == previous_wall,
           "end clock mismatch")
    demand(missed == original["overruns"] == 0, "missed tick deadline")
    result = replay.outcome()
    demand(result == {key: original[key] for key in OUTCOME}, "timed replay state mismatch")
    demand(result["ticks"] == ticks and result["passes"] > 0 and original["io_ok"] is True,
           "missing forward progress")
    expected_cells = result["passes"] if cfg.mode == "collect" else 0
    demand(result["cells"] == expected_cells, "cell objective failed")
    return {**result, "elapsed_ns": elapsed, "max_late_ns": max_late}


def verify(directory):
    expected = {"run.json"} | {f"{mode}.{ext}" for mode in MODES for ext in ("bin", "log", "json")}
    demand(checked_files(directory) == expected, "unexpected or missing paced files")
    record = json.loads((directory / "run.json").read_text())
    demand(record["source"] == git("rev-parse", "HEAD") and record["schema"] == SCHEMA,
           "paced source identity mismatch")
    demand(record["profile"] in PROFILES and PROFILES[record["profile"]] == record["ticks_each"],
           "profile duration mismatch")
    demand(record["exit_codes"] == dict.fromkeys(MODES, 0), "paced worker failed")
    demand(record["lifecycle"] == PROCESS_LIFECYCLE, "segmented execution")
    demand(record["controllers"] == {mode: asdict(config(mode)) for mode in MODES},
           "unexpected controller inputs")
    results = {mode: verify_trace(directory / f"{mode}.bin",
                                  json.loads((directory / f"{mode}.json").read_text()),
                                  config(mode), record["ticks_each"]) for mode in MODES}
    return {"source": record["source"], "profile": record["profile"], "outcomes": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "verify"))
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("--profile", choices=tuple(PROFILES), default="day")
    args = parser.parse_args()
    if args.command == "run" and len(args.paths) == 2:
        destination = run(args.paths[0].resolve(), args.paths[1], args.profile)
        print(f"Recorded {destination}")
    elif args.command == "verify" and len(args.paths) == 1:
        print(json.dumps(verify(args.paths[0]), sort_keys=True))
    else:
        parser.error("run requires executable and output, verify requires one bundle")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Soak rejected: {error}")
