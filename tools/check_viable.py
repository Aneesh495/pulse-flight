"""Independent checker for every edge, all shears and arbitrary chunk composition."""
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
        layer = {(310, 0)}
        chunk_edge = None
        # Intersects the pickup by phase 100 even at scroll 6. At scroll 8
        # the first possible pickup begins after phase 70.
        for phase in range(129):
            if 70 <= phase <= 103 and mode == "collect":
                require(all(318 <= y <= 382 for y, _ in layer), "pickup not guaranteed")
            if mode == "avoid":
                require(all(y < 316 for y, _ in layer), "avoidance enclosure fails")
            if phase == 128:
                chunk_edge = layer
                break
            layer = {(ny, nv) for state in layer for _, ny, nv in rows[state]}
        # Compute the phase-0 inductive set including all future chunk boundaries.
        start = chunk_edge | {(310, 0)}
        boundary = set()
        while start != boundary:
            boundary = start
            for phase in range(129):
                if 70 <= phase <= 103 and mode == "collect":
                    require(all(318 <= y <= 382 for y, _ in start), "later pickup may be missed")
                if phase != 128:
                    start = {(ny, nv) for state in start for _, ny, nv in rows[state]}
            start = start | boundary
        clearance = min(min(y - 236, 404 - y) for y, _ in rows)
        summaries.append((key, len(rows), len(boundary), clearance))
    require(not case_keys, "missing cases")
    return summaries


if __name__ == "__main__":
    for key, states, boundary, clearance in check(json.loads(Path(sys.argv[1]).read_text())):
        print(f"{key}: {states} states, {boundary} chunk-boundary states, {clearance} clearance")
