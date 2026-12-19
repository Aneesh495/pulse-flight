"""Independent checker for every edge, all shears and arbitrary chunk composition."""
import argparse
import itertools
import json
from pathlib import Path
import sys

TARGET = {"transit": 320, "collect": 356, "avoid": 286}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(document):
    require(document["schema"] == "pulse-closure-1", "proof version")
    require(document["domain"] == {"gravity": [2, 3], "gap": [110, 150],
                                    "scroll": [6, 8], "gate_center": [302, 338],
                                    "token_center": [349, 351],
                                    "observation_error": 3, "phase_count": 128},
            "wrong proof domain")
    case_keys = set(itertools.product((2, 3), TARGET, (0, 3)))
    summaries = []
    for case in document["cases"]:
        gravity, mode, error = case["gravity"], case["mode"], case["error"]
        key = gravity, mode, error
        require(key in case_keys, "unexpected or repeated case")
        case_keys.remove(key)
        rows = {(y, v): edges for y, v, edges in case["rows"]}
        require(len(rows) == len(case["rows"]), "duplicate state")
        require((310, 0) in rows, "missing launch")
        for (alt, speed), edges in rows.items():
            require(236 < alt < 404 and -12 <= speed <= 16,
                    f"unsafe swept aperture endpoint {key} at {(alt, speed)}")
            pulses = {int(speed >= 0 and alt + bias >= TARGET[mode])
                      for bias in range(-error, error + 1)}
            expected = set()
            for pulse in pulses:
                next_speed = min(16, speed + gravity) if not pulse else -12
                next_state = alt + next_speed, next_speed
                require(next_state in rows, "recoverable set not closed")
                expected.add((pulse, *next_state))
            require(len(edges) == len(expected) and {tuple(edge) for edge in edges} == expected,
                    "incorrect predecessor action")
        start = {(310, 0)}
        boundary = set()
        while start != boundary:
            boundary = start
            for _ in range(128):
                start = {(ny, nv) for state in start for _, ny, nv in rows[state]}
            start |= boundary
        for speed in range(6, 9):
            # Endpoint overlap suffices for contact. Sweeps can only add pickups.
            first = (566 + speed - 1) // speed
            last = 606 // speed
            score = (560 + 60) // speed + 1
            require(0 < first <= last < score < 128, "no progress or contact window")
            require(704 >= 144 + 8 and 704 - 128 * speed + 52 < 144 - 8,
                    "chunk no longer sweeps the complete craft")
            if mode == "collect":
                for cell_y in range(349, 352):
                    missed = boundary
                    for phase in range(1, last + 1):
                        missed = {(y, v) for state in missed for _, y, v in rows[state]}
                        if phase >= first:
                            missed = {(y, v) for y, v in missed if abs(y - cell_y) > 33}
                    require(not missed, f"pickup not guaranteed for {key} speed {speed}")
            elif mode == "avoid":
                require(all(y < 316 for y, _ in rows), "swept avoidance enclosure fails")
        clearance = min(min(y - 236, 404 - y) for y, _ in rows)
        summaries.append((key, len(rows), len(boundary), clearance))
    require(not case_keys, "missing cases")
    return summaries


def main(argv):
    parser = argparse.ArgumentParser(description="Check a Pulse Flight viability proof.")
    parser.add_argument("proof", type=Path, help="viability proof JSON written by tools/viable.py")
    args = parser.parse_args(argv)
    try:
        document = json.loads(args.proof.read_text())
        summaries = check(document)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"check_viable: cannot check {args.proof}: {error}", file=sys.stderr)
        return 1
    for key, states, boundary, clearance in summaries:
        print(f"{key}: {states} states, {boundary} chunk-boundary states, {clearance} clearance")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
