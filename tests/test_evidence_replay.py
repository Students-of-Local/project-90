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

from p90.schema import load_jsonl  # noqa: E402
from p90.script_runner import run_checker_batch  # noqa: E402

REPLAY_SHARDS = 8


def _discover_skills() -> list[Path]:
    return sorted(
        path
        for path in (ROOT / "skills").iterdir()
        if path.name != "_template" and (path / "manifest.json").is_file()
    )


class EvidenceReplay(unittest.TestCase):
    def _replay_shard(self, shard_index: int) -> None:
        skills = _discover_skills()[shard_index::REPLAY_SHARDS]
        checked = 0
        # Only replay saved outputs concurrently. Each checker runs in its own
        # staged subprocess. Preserve trial order for assertions and diagnostics.
        pool = self.enterContext(ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)))
        def _replay_one(skill: Path) -> list[tuple[str, str, dict, bool, str]]:
            cases = {
                str(case["id"]): case
                for case in load_jsonl(skill / "evals" / "heldout.jsonl")
            }
            checker = skill / "scripts" / "check.py"
            meta: list[tuple[str, dict]] = []
            batch_jobs: list[tuple[str, dict, str, bool]] = []
            for mode in ("bare", "bare_schema", "distilled"):
                path = ROOT / "results" / skill.name / f"heldout_{mode}.json"
                if not path.is_file():
                    continue
                evidence = json.loads(path.read_text(encoding="utf-8"))
                for trial in evidence.get("trials", []):
                    case = cases.get(str(trial.get("case_id")))
                    if case is None:
                        raise AssertionError(
                            f"{skill.name}/{mode}: trial for an unknown case {trial.get('case_id')!r}"
                        )
                    meta.append((mode, trial))
                    batch_jobs.append(("grade", case, trial.get("final_output") or "", True))
            if not batch_jobs:
                return []
            results = run_checker_batch(checker, batch_jobs, timeout=max(60.0, 0.25 * len(batch_jobs)))
            return [
                (skill.name, mode, trial, replay.passed, replay.output)
                for (mode, trial), replay in zip(meta, results)
            ]

        for skill, rows in zip(skills, pool.map(_replay_one, skills)):
            with self.subTest(skill=skill.name):
                for sname, mode, trial, passed, out in rows:
                    self.assertIs(
                        passed,
                        trial.get("grade_passed"),
                        f"{sname}/{mode}/{trial.get('case_id')}: recorded grade_passed={trial.get('grade_passed')} "
                        f"but the checker says {passed}: {out}",
                    )
                    checked += 1
        self.assertGreater(checked, 0, f"shard {shard_index}/{REPLAY_SHARDS} replayed zero trials")

    def test_shards_partition_every_skill(self) -> None:
        skills = _discover_skills()
        sharded = [s for i in range(REPLAY_SHARDS) for s in skills[i::REPLAY_SHARDS]]
        self.assertEqual(sorted(sharded), skills)
        total_trials = 0
        for skill in skills:
            for mode in ("bare", "bare_schema", "distilled"):
                path = ROOT / "results" / skill.name / f"heldout_{mode}.json"
                if path.is_file():
                    total_trials += len(json.loads(path.read_text(encoding="utf-8")).get("trials", []))
        self.assertGreaterEqual(total_trials, 600, f"only {total_trials} committed trials found")

    def test_replay_shard_0_of_8(self) -> None:
        self._replay_shard(0)

    def test_replay_shard_1_of_8(self) -> None:
        self._replay_shard(1)

    def test_replay_shard_2_of_8(self) -> None:
        self._replay_shard(2)

    def test_replay_shard_3_of_8(self) -> None:
        self._replay_shard(3)

    def test_replay_shard_4_of_8(self) -> None:
        self._replay_shard(4)

    def test_replay_shard_5_of_8(self) -> None:
        self._replay_shard(5)

    def test_replay_shard_6_of_8(self) -> None:
        self._replay_shard(6)

    def test_replay_shard_7_of_8(self) -> None:
        self._replay_shard(7)


if __name__ == "__main__":
    unittest.main()
