import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from rules import Config, Replay

class ReplayActionTypeTests(unittest.TestCase):
    def test_illegal_action_is_rejected_without_mutation(self):
        replay=Replay(Config(8,2,110,6,"transit","exact"))
        before=replay.outcome()
        for action in (0.0,1.0,"1",None,2):
            with self.assertRaises(ValueError):
                replay.advance(action)
            self.assertEqual(replay.outcome(),before)
        replay.advance(False)
        self.assertEqual(replay.tick,1)
        replay.advance(1)
        self.assertEqual(replay.tick,2)
