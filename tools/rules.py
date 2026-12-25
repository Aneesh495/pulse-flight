"""Scalar replay implementation. Imports no native or browser code."""
from dataclasses import dataclass

PERIOD = 128
RATE = 30
LIMIT = 4_000_000
MASK = (1 << 32) - 1
MODES = ("transit", "collect", "avoid")
TARGET = {"transit": 320, "collect": 356, "avoid": 286}
OUTCOME = ("ticks", "passes", "cells", "y", "velocity", "cause", "digest")


@dataclass(frozen=True, slots=True)
class Config:
    seed: int
    gravity: int
    gap: int
    scroll: int
    mode: str
    sensor: str

    def __post_init__(self):
        for value, lo, hi in (
            (self.seed, 0, MASK), (self.gravity, 1, 4),
            (self.gap, 9, 150), (self.scroll, 6, 8),
        ):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError("configuration outside supported bounds")
        if self.mode not in MODES or self.sensor not in ("exact", "delayed"):
            raise ValueError("unknown mode or sensor")


def mix(x):
    x = ((x ^ (x >> 16)) * 0x7FEB352D) & MASK
    x = ((x ^ (x >> 15)) * 0x846CA68B) & MASK
    return x ^ (x >> 16)


def course(config, chunk):
    key = mix(config.seed ^ (((chunk + 1) * 0x9E3779B9) & MASK))
    return (302 + key % 21, (key >> 16) % 32, 349 + (key >> 8) % 3)


def center(base, offset, phase):
    return base + 16 - abs(16 - (phase + offset) % 32)


def velocity(v, gravity, pulse):
    return -12 if pulse else min(16, v + gravity)


def vertical_extents(x, dx, left, right, y, dy):
    """Values at entry and exit of the x slab, scaled by dx > 0."""
    entry = max(0, left - x)
    exit = min(dx, right - x)
    if entry > exit:
        return None
    a, b = y * dx + dy * entry, y * dx + dy * exit
    return min(a, b), max(a, b)


def contact(config, y, new_y, phase, geometry, taken=False):
    base, offset, cell = geometry
    dx = config.scroll
    x = dx * phase - 560
    if x + dx < -8 or x > 60:
        return False, False, False
    c0 = center(base, offset, phase)
    c1 = center(base, offset, phase + 1)
    lo, hi = vertical_extents(x, dx, -8, 60, y - c0, new_y - y + c0 - c1)
    clearance = (config.gap - 8) * dx
    if lo <= -clearance or hi >= clearance:
        return True, False, False
    pickup = False
    if config.mode != "transit" and not taken:
        extents = vertical_extents(x, dx, 6, 46, y - cell, new_y - y)
        pickup = extents is not None and extents[0] <= 33 * dx and extents[1] >= -33 * dx
    return False, x + dx > 60 >= x, pickup


class Replay:
    def __init__(self, config):
        self.config = config
        self.y, self.v, self.tick = 310, 0, 0
        self.passes = self.cells = self.cause = 0
        self.hash = 2166136261
        self.taken = False
        self.geometry = course(config, 0)
        self.previous_y = self.y
        self.previous_v = 0
        self.previous_pulse = False

    def expected_action(self):
        obs, v = self.y, self.v
        if self.config.sensor == "delayed" and self.tick >= 2:
            v = velocity(self.previous_v, self.config.gravity, self.previous_pulse)
            obs = self.previous_y + v + mix(self.tick ^ 0xB9B33A8D) % 7 - 3
        return v >= 0 and obs >= TARGET[self.config.mode]

    def advance(self, action):
        if (self.cause or self.tick == LIMIT or type(action) not in (int, bool)
                or action not in (0, 1)):
            raise ValueError("action beyond terminal state or illegal action")
        cfg = self.config
        phase = self.tick % PERIOD
        self.previous_y, self.previous_v = self.y, self.v
        self.previous_pulse = action
        self.v = velocity(self.v, cfg.gravity, action)
        self.y += self.v
        self.tick += 1
        if self.y <= 8 or self.y >= 632:
            self.cause = 1
        else:
            dead, scored, pickup = contact(
                cfg, self.previous_y, self.y, phase, self.geometry, self.taken
            )
            self.cause = 2 if dead else 0
            self.passes += scored
            self.cells += pickup
            self.taken |= pickup
        if phase == PERIOD - 1:
            self.geometry = course(cfg, self.tick // PERIOD)
            self.taken = False
        for value in (self.tick, self.y, self.v, self.passes, self.cells, self.cause, action):
            self.hash = ((self.hash ^ value) * 16777619) & MASK

    def outcome(self):
        return dict(zip(OUTCOME, (
            self.tick, self.passes, self.cells, self.y, self.v,
            ("alive", "hull", "gate")[self.cause], f"{self.hash:08x}",
        )))

    def run(self, ticks, actions=None):
        if type(ticks) is not int or not 0 <= ticks <= LIMIT:
            raise ValueError("invalid replay length")
        consumed = 0
        for i in range(ticks):
            pulse = self.expected_action()
            if actions is not None:
                if i >= len(actions):
                    raise ValueError(f"pulse record ends before tick {i}")
                if actions[i] != 48 + pulse:
                    raise ValueError(f"controller action mismatch at tick {i}")
            self.advance(pulse)
            consumed += 1
            if self.cause:
                break
        if actions is not None and len(actions) != consumed:
            raise ValueError("pulse record continues after replay")
        return self.outcome()
