"""Rule 6 of research/PILOT-DIAGNOSIS.md "Factory change": dev passes twice (cases 21 to 23).

dev_eval passes only after two consecutive evaluations of the same skill version, each with 0 failures over dev plus
validation. A fix round changes the version and starts the count again. The confirming evaluation spends no fix
round; when it fails, the fix round that follows counts against the limit as usual.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from p90.factory.author import FIX_ROUNDS, Author
from p90.factory.family import SEEDS
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness

VALIDATION = f"{SKILL}/evals/validation.jsonl"
HAIKU = "claude-haiku-5-5"
CLEAN: set[str] = set()
TWO = {"d-10-0", "v-10-0"}  # 2 failures: one dev row, one validation row
ONE = {"d-11-0"}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def fix(n: int) -> tuple[str, str]:
    return reply({SKILL_MD_PATH: f"---\nname: demo-fam\ndescription: try {n}\n---\n\n# Try {n}\n"}), HAIKU


class DevPassesTwice(Harness):
    """dev_eval on the harness spec commit; each evaluation fails the ids listed for it, in order."""

    def setUp(self) -> None:
        super().setUp()
        self.runs: list[set[str]] = []
        self.evaluated = 0
        self.calls: list[tuple[int, str]] = []  # (first seed, hash of the graded skill folder) per evaluation

    def evaluate(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1) -> dict:
        if not self.runs:
            raise AssertionError(f"evaluation {self.evaluated + 1} was not planned")
        failing = self.runs.pop(0)
        self.evaluated += 1
        files = sorted(p for p in (root / SKILL).rglob("*") if p.is_file() and "evals" not in p.parts)
        self.calls.append((first_seed, hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()))
        cases = [*jsonl(root / SKILL / "evals" / "dev.jsonl"), *jsonl(root / VALIDATION)]
        trials = [{"case_id": c["id"], "seed": 1, "grade_passed": c["id"] not in failing, "final_output": "{}",
                   "grade_log": "FIX: name must be str."} for c in cases]
        return {"summary": {"failures": len(failing)}, "trials": trials}

    def run_dev(self, runs: list[set[str]], replies: list[tuple[str, str]]) -> None:
        self.runs, self.router.replies, self.evaluated, self.calls = list(runs), list(replies), 0, []
        Author(router=self.router, model="student-1", state=self.state, evaluate=self.evaluate)(
            context(self.worktree, "dev_eval"))

    def dev_outcomes(self) -> list[tuple[str, bool]]:
        return [(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"]

    def test_case_22_clean_then_clean_passes(self) -> None:
        self.run_dev([CLEAN, CLEAN], [])
        self.assertEqual((self.evaluated, self.router.calls), (2, []))

    def test_case_21_clean_then_two_failures_starts_a_fix_round(self) -> None:
        self.run_dev([CLEAN, TWO, CLEAN, CLEAN], [fix(1)])
        self.assertEqual(self.evaluated, 4)
        self.assertEqual(len(self.router.calls), 1)  # the stage did not pass on the first clean run
        prompt = self.router.calls[0]["prompt"]
        self.assertIn("# Fix round 1:", prompt)
        self.assertIn("fails 2 ", prompt)
        self.assertIn("d-10-0", prompt)
        self.assertEqual(self.dev_outcomes(), [(HAIKU, True)])

    def test_one_clean_run_after_a_fix_is_not_enough(self) -> None:
        with self.assertLogs("p90.factory", "INFO") as logs:
            self.run_dev([TWO, CLEAN, TWO, CLEAN, CLEAN], [fix(1), fix(2)])
        self.assertEqual((self.evaluated, len(self.router.calls)), (5, 2))
        self.assertEqual(self.dev_outcomes(), [(HAIKU, False), (HAIKU, True)])  # fixer 1 passed once, then failed
        confirming = [line for line in logs.output if "(confirming run)" in line]
        self.assertEqual(len(confirming), 2)

    def test_case_23_one_clean_run_on_version_2_does_not_pass(self) -> None:
        # version 1: clean, then 1 failure; fix round; version 2: clean once. A pass needs a fourth evaluation.
        with self.assertRaisesRegex(AssertionError, "^evaluation 4 was not planned$"):
            self.run_dev([CLEAN, ONE, CLEAN], [fix(1)])
        self.assertEqual(len(self.router.calls), 1)
        self.run_dev([CLEAN, ONE, CLEAN, CLEAN], [fix(1)])
        self.assertEqual(self.evaluated, 4)

    def test_case_21_a_fix_round_after_a_failed_confirming_run_counts_against_the_limit(self) -> None:
        runs = [CLEAN, TWO] * (FIX_ROUNDS + 1)
        with self.assertRaisesRegex(QueueError, rf"^dev 2 failures \(1 dev, 1 validation\) after {FIX_ROUNDS} fix rounds$"):
            self.run_dev(runs, [fix(n) for n in range(1, FIX_ROUNDS + 1)])
        self.assertEqual((self.evaluated, len(self.router.calls)), (2 * (FIX_ROUNDS + 1), FIX_ROUNDS))
        self.assertEqual(self.dev_outcomes(), [(HAIKU, False)] * FIX_ROUNDS)

    def test_the_confirming_run_uses_new_seeds_on_the_same_skill(self) -> None:
        # Seeded sampling repeats a reply for a (seed, case) pair, so a confirming run on the first run's seeds would
        # replay it. Version 1: clean, then a failure on fresh seeds; fix; version 2: clean twice.
        self.run_dev([CLEAN, ONE, CLEAN, CLEAN], [fix(1)])
        seeds = [first for first, _ in self.calls]
        self.assertEqual(seeds, [1, SEEDS + 1, 1, SEEDS + 1])
        skill = [digest for _, digest in self.calls]
        self.assertEqual(skill[0], skill[1])  # the confirming run grades the same version
        self.assertEqual(skill[2], skill[3])
        self.assertNotEqual(skill[1], skill[2])  # the fix round changed it


if __name__ == "__main__":
    import unittest

    unittest.main()
