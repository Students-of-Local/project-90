"""The committed O*NET 31.0 file is exactly the pinned population."""
from __future__ import annotations

import hashlib
import subprocess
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
        self.assertEqual((chosen[:5], chosen[-1]), (["5", "16", "292", "364", "568"], "23933"))
        seed = frame.seed_from_sha256(src["sha256"])
        ranks = sorted(rows, key=lambda r: (hashlib.sha256(f"{seed}:{r['task_id']}".encode("ascii")).hexdigest(), int(r["task_id"])))
        self.assertEqual(chosen, sorted((r["task_id"] for r in ranks[:200]), key=int))

    def test_checkout_keeps_the_pinned_bytes(self) -> None:
        out = subprocess.run(["git", "-C", str(ROOT), "check-attr", "text", "--", "research/frame/onet/task_statements.csv"],
                             check=True, capture_output=True, text=True).stdout
        self.assertIn("text: unset", out)


if __name__ == "__main__":
    unittest.main()
