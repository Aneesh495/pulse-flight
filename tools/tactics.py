"""Solve a revealed chunk exactly and emit reproducible infeasibility witnesses."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from rules import Config, Replay, velocity
from viable import closure, exact


def bin_index(value, width):
    return (value // width) * width


def velocity_bins(gravity, width):
    """Conservative relative y / velocity boxes for every source velocity bin."""
    if not 1 <= width <= 16:
        raise ValueError("velocity bin width must be 1–16")
    rows = {}
    for current in range(-12, 17):
        for pulse in (False, True):
            target = velocity(current, gravity, pulse)
            key = (bin_index(current, width), int(pulse), bin_index(target, width))
            rows.setdefault(key, []).append(target)
    return [{"before_bin": before, "pulse": pulse, "after_bin": after,
             "displacement": [min(values), max(values)]}
            for (before, pulse, after), values in sorted(rows.items())]


def faster_witness():
    """A synthetic static aperture with a four-unit deadline."""
    wall_plane = 24
    keep = {}
    for scroll in (6, 8):
        deadline = (wall_plane + scroll - 1) // scroll
        frontier = {(348, 16)}
        for _ in range(deadline):
            frontier = {(y + nv, nv) for y, v in frontier for pulse in (0, 1)
                        for nv in (velocity(v, 2, pulse),)}
        legal = [y for y, _ in frontier if 280 < y < 304]
        keep[scroll] = {"deadline_ticks": deadline, "closest_y": min(y for y, _ in frontier),
                        "legal_altitudes": sorted(set(legal))}
    assert keep[6]["legal_altitudes"] and not keep[8]["legal_altitudes"]
    return {"start_y": 348, "start_velocity": 16, "gravity": 2, "remaining_horizontal": wall_plane,
            "required_open_interval": [280, 304], "by_speed": keep}


def witnesses():
    return {
        "closed_aperture": {"wall_half_gap": 8, "craft_half_height": 8,
                            "strict_center_interval": [320, 320], "has_survivor": False},
        "closing_time": faster_witness(),
        "forced_pickup": {"wall_half_gap": 25, "craft_half_height": 8, "gate_center": 350,
                          "cell_center": 350, "cell_reach": 33,
                          "survivable_center_interval": [333, 367],
                          "contact_center_interval": [317, 383],
                          "token_plane_crossing_required": True},
    }


def solve(cfg, horizon, width, recover):
    terminal = None
    if recover:
        terminal = {(y, v) for y, v, _ in closure(cfg.gravity, cfg.mode, 3)}
    evaluation = exact(cfg, {(310, 0, False)}, horizon, cfg.mode, terminal)
    witness = evaluation["witness"]
    if witness is not None:
        replay = Replay(cfg)
        for action in witness["actions"]:
            replay.advance(int(action))
        assert not replay.cause
        assert not recover or (replay.y, replay.v) in terminal
        expected = witness["terminal"]
        # Terminal pickup flag is retained by the solver at a chunk boundary.
        assert [replay.y, replay.v] == expected[:2]
        assert bool(replay.cells) == expected[2]
        witness["replay"] = replay.outcome()
    return {"config": asdict(cfg), "horizon": horizon, "recoverable_terminal": recover,
            "search": evaluation, "velocity_bin_width": width,
            "velocity_overapproximation": velocity_bins(cfg.gravity, width),
            "infeasibility_witnesses": witnesses()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--gravity", type=int, default=2)
    parser.add_argument("--gap", type=int, default=110)
    parser.add_argument("--scroll", type=int, default=7)
    parser.add_argument("--mode", choices=("transit", "collect", "avoid"), default="collect")
    parser.add_argument("--horizon", type=int, default=128)
    parser.add_argument("--bin-width", type=int, default=4)
    parser.add_argument("--recover", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cfg = Config(args.seed, args.gravity, args.gap, args.scroll, args.mode, "exact")
    result = solve(cfg, args.horizon, args.bin_width, args.recover)
    text = json.dumps(result, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
