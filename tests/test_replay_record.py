from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from rules import Config, Replay


class ReplayRecordTests(unittest.TestCase):
    def test_short_and_long_records_rejected(self):
        cfg = Config(1, 2, 110, 7, "transit", "exact")
        for record in (b"", b"00"):
            with self.subTest(record=record), self.assertRaises(ValueError):
                Replay(cfg).run(1, record)

    def test_exact_record_replays(self):
        cfg = Config(1, 2, 110, 7, "transit", "exact")
        self.assertEqual(Replay(cfg).run(1, b"0"), Replay(cfg).run(1))

    def test_fractional_and_boolean_tick_counts_rejected(self):
        cfg = Config(1, 2, 110, 7, "transit", "exact")
        for ticks in (True, 1.5):
            with self.subTest(ticks=ticks), self.assertRaises(ValueError):
                Replay(cfg).run(ticks)
