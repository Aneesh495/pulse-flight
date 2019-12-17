import copy
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_viable import check
from rules import Config, Replay, contact, vertical_extents
from viable import exact, generate
from tactics import velocity_bins, witnesses


class DomainTests(unittest.TestCase):
    def test_vertical_extents(self):
        for x, y, dy in itertools.product(range(-5, 5), repeat=3):
            actual = vertical_extents(x, 4, -1, 1, y, dy)
            values = [y * 4 + dy * t for t in range(5) if -1 <= x + t <= 1]
            self.assertEqual(actual, (min(values), max(values)) if values else None)

    def test_scoring_is_suppressed_by_late_contact(self):
        cfg = Config(0, 2, 110, 6, "collect", "exact")
        self.assertEqual(contact(cfg, 310, 313, 103, (310, 0, 350)), (False, True, False))
        self.assertEqual(contact(cfg, 414, 444, 103, (310, 0, 350)), (True, False, False))

    def test_proof_forgery(self):
        source = generate()
        self.assertEqual(len(check(source)), 12)
        tampered = copy.deepcopy(source)
        tampered["cases"][0]["rows"][0][2][0][1] += 1
        with self.assertRaisesRegex(ValueError, "incorrect predecessor action"):
            check(tampered)

    def test_backward_search_against_brute_force(self):
        cfg = Config(37, 2, 110, 7, "collect", "exact")
        states = set()
        for action in itertools.product((0, 1), repeat=7):
            run = Replay(cfg)
            for pulse in action:
                run.advance(pulse)
            states.add((run.y, run.v, run.taken))
        actual = exact(cfg, {(310, 0, False)}, 7, "collect")
        self.assertEqual(actual["reachable"][-1], len(states))
        self.assertEqual(actual["witness"]["score"], 0)
        impossible = exact(cfg, {(310, 0, False)}, 7, "transit", {(8, 0)})
        self.assertIsNone(impossible["witness"])

    def test_velocity_bins_enclose_every_integer_transition(self):
        for gravity, width in itertools.product(range(1, 5), (1, 3, 4, 8, 16)):
            bins = velocity_bins(gravity, width)
            for speed in range(-12, 17):
                for pulse in (0, 1):
                    new = -12 if pulse else min(16, speed + gravity)
                    self.assertTrue(any(
                        pair["before_bin"] <= speed < pair["before_bin"] + width
                        and pair["pulse"] == pulse
                        and pair["after_bin"] <= new < pair["after_bin"] + width
                        and pair["displacement"][0] <= new <= pair["displacement"][1]
                        for pair in bins
                    ))

    def test_explicit_infeasibility_witnesses(self):
        evidence = witnesses()
        self.assertEqual(evidence["closed_aperture"]["strict_center_interval"], [320, 320])
        speeds = evidence["closing_time"]["by_speed"]
        self.assertTrue(speeds[6]["legal_altitudes"])
        self.assertFalse(speeds[8]["legal_altitudes"])
        survive = evidence["forced_pickup"]["survivable_center_interval"]
        pickup = evidence["forced_pickup"]["contact_center_interval"]
        self.assertTrue(pickup[0] < survive[0] < survive[1] < pickup[1])


if __name__ == "__main__":
    unittest.main()
