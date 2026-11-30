"""The committed O*NET 31.0 file is exactly the pinned population."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402

REAL_FRAME = ROOT / "research" / "frame"


class TestPinnedPopulation(unittest.TestCase):
    def test_committed_file_matches_the_pin(self) -> None:
        rows, src = frame.load_population(REAL_FRAME)
        self.assertEqual(len(rows), 18838)
        self.assertEqual(len({row["soc"] for row in rows}), src["occupations"])
        self.assertEqual(len({row["group"] for row in rows}), 22)
        self.assertEqual(frame.fetch(REAL_FRAME, opener=None)[1], "verified")

    def test_recheck_draw_is_fixed(self) -> None:
        rows, src = frame.load_population(REAL_FRAME)
        chosen = frame.recheck_ids(rows, src["sha256"])
        self.assertEqual(len(chosen), 200)
        self.assertEqual(frame.seed_from_sha256(src["sha256"]), 1565949921337027671)
        self.assertEqual((chosen[:5], chosen[-1]), (["198", "322", "448", "516", "553"], "24002"))


if __name__ == "__main__":
    unittest.main()
