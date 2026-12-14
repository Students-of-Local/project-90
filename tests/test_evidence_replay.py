"""Replay every committed trial through the skill's real checker.

A `grade_passed: true` in `results/` is a claim made by one run. This test re-derives it from the
recorded `final_output`, the held-out case, and `scripts/check.py`, so a fabricated pass flag, a
weakened checker, or stale evidence cannot survive CI. This is the P side of P vs NP checked against
the actual P.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker  # noqa: E402
from p90.schema import load_jsonl  # noqa: E402


class EvidenceReplay(unittest.TestCase):
    def test_every_recorded_verdict_replays_through_the_checker(self) -> None:
        skills = sorted(
            path
            for path in (ROOT / "skills").iterdir()
            if path.name != "_template" and (path / "manifest.json").is_file()
        )
        checked = 0
        # Only replay saved outputs concurrently. Each checker runs in its own
        # staged subprocess. Preserve trial order for assertions and diagnostics.
        pool = self.enterContext(ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)))
        for skill in skills:
            with self.subTest(skill=skill.name):
                cases = {
                    str(case["id"]): case
                    for case in load_jsonl(skill / "evals" / "heldout.jsonl")
                }
                checker = skill / "scripts" / "check.py"
                for mode in ("bare", "bare_schema", "distilled"):
                    path = ROOT / "results" / skill.name / f"heldout_{mode}.json"
                    if not path.is_file():
                        continue
                    evidence = json.loads(path.read_text(encoding="utf-8"))
                    jobs = []
                    for trial in evidence.get("trials", []):
                        case = cases.get(str(trial.get("case_id")))
                        self.assertIsNotNone(
                            case,
                            f"{skill.name}/{mode}: trial for an unknown case {trial.get('case_id')!r}",
                        )
                        job = pool.submit(
                            run_checker, checker, "grade", case, trial.get("final_output") or ""
                        )
                        jobs.append((trial, job))
                    for trial, job in jobs:
                        replay = job.result()
                        self.assertIs(
                            replay.passed,
                            trial.get("grade_passed"),
                            f"{skill.name}/{mode}/{trial.get('case_id')}: recorded grade_passed={trial.get('grade_passed')} "
                            f"but the checker says {replay.passed}: {replay.output}",
                        )
                        checked += 1
        self.assertGreaterEqual(
            checked, 600, f"only {checked} committed trials were replayed"
        )


if __name__ == "__main__":
    unittest.main()
