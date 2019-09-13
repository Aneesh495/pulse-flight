"""Construct a finite robust transition certificate and exact chunk examples."""
import argparse
from collections import deque
import json
from pathlib import Path
from rules import Config, MODES, TARGET, contact, course, velocity

DOMAIN = {"gravity": [2, 3], "gap": [110, 150], "scroll": [6, 8],
          "gate_center": [302, 338], "token_center": [349, 351],
          "observation_error": 3, "phase_count": 128}


def policy_choices(y, v, target, error):
    return sorted({int(v >= 0 and y - error >= target), int(v >= 0 and y + error >= target)})


def closure(gravity, mode, error):
    start = (310, 0)
    queue = deque([start])
    rows = {}
    while queue:
        y, v = queue.popleft()
        if (y, v) in rows:
            continue
        successors = []
        for action in policy_choices(y, v, TARGET[mode], error):
            nv = velocity(v, gravity, action)
            ny = y + nv
            if not 8 < ny < 632:
                raise ValueError("unsafe policy closure")
            successors.append([action, ny, nv])
            queue.append((ny, nv))
        rows[y, v] = successors
    return [[y, v, rows[y, v]] for y, v in sorted(rows)]


def successors(cfg, phase, state, geometry):
    y, v, taken = state
    for pulse in (0, 1):
        nv = velocity(v, cfg.gravity, pulse)
        ny = y + nv
        if 8 < ny < 632:
            dead, _, pickup = contact(cfg, y, ny, phase, geometry, taken)
            if not dead:
                yield pulse, (ny, nv, bool(taken or pickup))


def exact(cfg, initial, horizon, objective, terminal=None):
    """Forward exact states, then a backward value and witness on that domain."""
    if not 1 <= horizon <= 128 or objective not in ("collect", "avoid", "transit"):
        raise ValueError("expected a 1–128 tick chunk and a supported objective")
    geometry = course(cfg, 0)
    layers = [set(initial)]
    for phase in range(horizon):
        after = set()
        for state in layers[-1]:
            for _, nxt in successors(cfg, phase, state, geometry):
                if objective != "avoid" or not nxt[2]:
                    after.add(nxt)
        layers.append(after)
    value = {
        state: int(state[2]) if objective == "collect" else 0
        for state in layers[-1]
        if terminal is None or state[:2] in terminal
    }
    actions = [{} for _ in range(horizon)]
    kernel_sizes = [len(value)]
    for phase in reversed(range(horizon)):
        previous = {}
        for state in layers[phase]:
            admissible = [(value[nxt], -pulse, nxt)
                          for pulse, nxt in successors(cfg, phase, state, geometry)
                          if nxt in value]
            if admissible:
                score, neg_pulse, nxt = max(admissible)
                previous[state] = score
                actions[phase][state] = (-neg_pulse, nxt)
        value = previous
        kernel_sizes.append(len(value))
    witness = None
    if value:
        state = min(value, key=lambda state: (-value[state], state))
        score = value[state]
        bits = []
        for phase in range(horizon):
            pulse, state = actions[phase][state]
            bits.append(str(pulse))
        witness = {"score": score, "actions": "".join(bits), "terminal": list(state)}
    return {"reachable": [len(layer) for layer in layers], "viable": kernel_sizes[::-1],
            "witness": witness}


def generate():
    cases = []
    for g in DOMAIN["gravity"]:
        for mode in MODES:
            for e in (0, 3):
                cases.append({"gravity": g, "mode": mode, "error": e,
                              "rows": closure(g, mode, e)})
    return {"schema": "pulse-closure-1", "domain": DOMAIN, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = generate()
    args.output.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    print(f"Constructed {len(payload['cases'])} robust finite-state closures")


if __name__ == "__main__":
    main()
