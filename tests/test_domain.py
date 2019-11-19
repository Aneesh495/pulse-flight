import copy
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_viable import check
from rules import Config, Replay, contact, vertical_extents
from viable import exact, generate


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


if __name__ == "__main__":
    unittest.main()
