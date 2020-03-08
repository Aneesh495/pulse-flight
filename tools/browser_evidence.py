"""Independently check every pulse from the frozen offline Chromium campaign."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys

from evidence import ROOT, demand, git, hashfile
from rules import Config, Replay, RATE

PLAN = ROOT / "tests/fixtures/browser-campaign.json"
MAX_ACTIONS = 120_000


def read_json(path, limit=195_000):
    hashfile(path, limit)
    return json.loads(path.read_text())


def verify(directory):
    plan = read_json(PLAN)
    run = read_json(directory / "run.json")
    demand(run["schema"] == plan["schema"] and run["source"] == git("rev-parse", "HEAD"),
           "browser campaign source or schema mismatch")
    demand(run["rate"] == plan["rate"] and isinstance(run["browser"], str) and run["browser"],
           "wrong browser campaign settings")
    case_ids = [case["id"] for case in plan["cases"]]
    demand(case_ids == [case["id"] for case in run["cases"]], "browser campaign denominator mismatch")
    demand({path.name for path in directory.iterdir()} == {"run.json", *(f"{name}.json" for name in case_ids)},
           "browser campaign files missing or unexpected")
    results = {}
    for case, measured in zip(plan["cases"], run["cases"], strict=True):
        case_id = case["id"]
        cfg = Config(**{k: v for k, v in case.items() if k != "id"})
        row = read_json(directory / f"{case_id}.json")
        demand(row["schema"] == "pulse-replay-2" and row["controller"] == "rendered-marker" and
               row["config"] == asdict(cfg) and row["segmented"] is True, f"{case_id}: wrong replay identity")
        actions = row["actions"]
        demand(isinstance(actions, str) and 0 < len(actions) <= MAX_ACTIONS and re.fullmatch("[01]+", actions),
               f"{case_id}: invalid pulse record")
        ticks = len(actions)
        demand(row["events"] == [{"kind": "launch", "tick": 0}, {"kind": "rate", "tick": 0},
                                 {"kind": "end", "tick": ticks}], f"{case_id}: unexpected lifecycle")
        demand(type(measured["elapsed_ms"]) is int and measured["elapsed_ms"] > 0 and
               measured["elapsed_ms"] >= ticks * 1000 / (RATE * run["rate"]) - 100,
               f"{case_id}: invalid harness duration")
        scalar = Replay(cfg).run(ticks, actions.encode("ascii"))
        demand(scalar == row["outcome"], f"{case_id}: independent rendered trace mismatch")
        demand(scalar["cause"] == "alive" and scalar["ticks"] == ticks and
               scalar["passes"] >= plan["minimum_passes"], f"{case_id}: progress or survival failed")
        demand(scalar["cells"] == (scalar["passes"] if cfg.mode == "collect" else 0),
               f"{case_id}: cell objective failed")
        results[case_id] = {**scalar, "harness_elapsed_ms": measured["elapsed_ms"]}
    return {"source": run["source"], "browser": run["browser"], "playback_rate": run["rate"],
            "observed_cases": len(results), "observed_ticks": sum(case["ticks"] for case in results.values()),
            "observed_passes": sum(case["passes"] for case in results.values()), "cases": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        print(json.dumps(verify(parser.parse_args().directory), sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Browser evidence rejected: {exc}")
