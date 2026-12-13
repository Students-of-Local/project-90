"""Negative controls for P90's evidence gate: a vacuous proof must never certify.

Every test here starts from evidence the old gate accepted (a summary that says 30/30) and breaks
one thing a real run cannot break. Each mutation must produce its own named reason, so the gate
cannot pass by accident: removing the guard makes exactly one test fail.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from p90.catalog import evaluate_certification, skill_evidence_hashes
from p90.schema import load_jsonl, load_skill
from tests.test_decision import SCHEMA, dev_rows, write_skill

SKILL = "demo"
MODES = ("bare", "distilled")


class EvidenceGate(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skill_dir = write_skill(
            self.root,
            SKILL,
            SCHEMA,
            {"dev.jsonl": dev_rows(5), "heldout.jsonl": dev_rows(10, "h")},
        )
        self.heldout_ids = [
            case["id"]
            for case in load_jsonl(self.skill_dir / "evals" / "heldout.jsonl")
        ]

    def trials(
        self, mode: str, *, passed: int | None = None, seeds: int = 3
    ) -> list[dict]:
        total = len(self.heldout_ids) * seeds
        pass_count = total if passed is None else passed
        rows = []
        for index, seed in enumerate(
            seed for _case in self.heldout_ids for seed in range(1, seeds + 1)
        ):
            case_id = self.heldout_ids[index // seeds]
            rows.append(
                {
                    "case_id": case_id,
                    "seed": seed,
                    "mode": mode,
                    "grade_passed": index < pass_count,
                    "final_output": f"{mode}-{case_id}-{seed}",
                }
            )
        return rows

    def evidence(
        self,
        mode: str,
        *,
        trials: list[dict] | None = None,
        passed: int | None = None,
        provenance: bool = True,
        sampling: dict | None = None,
        cases_count: int | None = None,
    ) -> dict:
        rows = self.trials(mode, passed=passed) if trials is None else trials
        summary_passed = sum(1 for trial in rows if trial.get("grade_passed") is True)
        summary = {
            "passed": summary_passed,
            "total": len(rows),
            "failures": len(rows) - summary_passed,
            "pass_rate": round((summary_passed / len(rows)) * 100.0, 2)
            if rows
            else 0.0,
            "zero_failures": summary_passed == len(rows) and bool(rows),
        }
        data = {
            "skill_id": SKILL,
            "mode": mode,
            "split": "heldout",
            "seeds": 3,
            "cases_count": len(self.heldout_ids)
            if cases_count is None
            else cases_count,
            "model": {
                "model": "LFM3-1.7B",
                "parameter_count_b": 1.7,
                "disk_size_gb": 1.1,
            },
            "sampling": sampling
            or {"temperature": 0.1, "max_tokens": 128, "think": False},
            "summary": summary,
            "trials": rows,
        }
        if provenance:
            data["provenance"] = skill_evidence_hashes(load_skill(SKILL, self.root))
        return data

    def write(
        self,
        bare: dict | None = None,
        distilled: dict | None = None,
        *,
        write_bare: bool = True,
    ) -> None:
        out = self.root / "results" / SKILL
        out.mkdir(parents=True, exist_ok=True)
        if write_bare:
            (out / "heldout_bare.json").write_text(
                json.dumps(bare or self.evidence("bare", passed=12)), encoding="utf-8"
            )
        (out / "heldout_distilled.json").write_text(
            json.dumps(distilled or self.evidence("distilled")), encoding="utf-8"
        )

    def reasons(self) -> list[str]:
        return evaluate_certification(SKILL, self.root).reasons

    def assert_rejects(self, needle: str) -> None:
        reasons = self.reasons()
        self.assertTrue(any(needle in reason for reason in reasons), reasons)

    # The honest baseline: this exact evidence must certify, or every negative test below proves nothing.
    def test_consistent_evidence_certifies(self) -> None:
        self.write()
        self.assertEqual(self.reasons(), [])

    def test_summary_cannot_outrun_the_trials(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][0]["grade_passed"] = False
        evidence["summary"].update(
            passed=30, failures=0, zero_failures=True, pass_rate=100.0
        )
        self.write(distilled=evidence)
        self.assert_rejects("summary passed 30 != 29 passing trials")

    def test_missing_trials_are_not_a_full_run(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"].pop()
        self.write(distilled=evidence)
        self.assert_rejects("not 10 held-out cases x 3 seeds")

    def test_one_case_missing_from_every_seed(self) -> None:
        evidence = self.evidence("distilled")
        dropped = self.heldout_ids[0]
        evidence["trials"] = [t for t in evidence["trials"] if t["case_id"] != dropped]
        self.write(distilled=evidence)
        self.assert_rejects("does not cover each held-out case once per seed")

    def test_repeated_trial_for_one_case_and_seed(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][1]["seed"] = evidence["trials"][0]["seed"]
        self.write(distilled=evidence)
        self.assert_rejects("repeats trials")

    def test_trial_outside_the_declared_seeds(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][-1]["seed"] = 4
        self.write(distilled=evidence)
        self.assert_rejects("seed 4 is outside 1..3")

    def test_trial_for_a_case_not_in_heldout(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][0]["case_id"] = "ghost-case"
        self.write(distilled=evidence)
        self.assert_rejects("case_id 'ghost-case' is not a held-out case")

    def test_trial_claiming_another_mode(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][0]["mode"] = "bare"
        self.write(distilled=evidence)
        self.assert_rejects("mode is 'bare'")

    def test_empty_output_is_not_a_pass(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][0]["final_output"] = "   "
        self.write(distilled=evidence)
        self.assert_rejects("empty final_output")

    def test_one_canned_output_cannot_fill_every_trial(self) -> None:
        evidence = self.evidence("distilled")
        for trial in evidence["trials"]:
            trial["final_output"] = "same answer"
        self.write(distilled=evidence)
        self.assert_rejects("one identical output for every trial")

    def test_cases_count_must_match_the_heldout_file(self) -> None:
        self.write(distilled=self.evidence("distilled", cases_count=9))
        self.assert_rejects("cases_count 9 != 10 held-out cases")

    def test_evidence_without_provenance_is_not_bound(self) -> None:
        self.write(bare=self.evidence("bare", provenance=False))
        self.assert_rejects("no provenance block")

    def test_stale_evidence_is_rejected_after_a_skill_edit(self) -> None:
        self.write()
        self.assertEqual(self.reasons(), [])
        manifest = self.skill_dir / "manifest.json"
        manifest.write_text(
            json.dumps(
                {**json.loads(manifest.read_text()), "title": "Edited after cert"}
            ),
            encoding="utf-8",
        )
        self.assert_rejects("evidence provenance manifest_sha256 does not match")

    def test_a_b_and_sampling_must_match(self) -> None:
        self.write(
            bare=self.evidence(
                "bare",
                passed=12,
                sampling={"temperature": 0.7, "max_tokens": 128, "think": False},
            )
        )
        self.assert_rejects("bare sampling temperature=0.7 != distilled 0.1")

    def test_a_b_must_cover_the_same_cases(self) -> None:
        bare = self.evidence("bare", passed=12)
        bare["trials"] = [
            t for t in bare["trials"] if t["case_id"] != self.heldout_ids[0]
        ]
        self.write(bare=bare)
        self.assert_rejects(
            "bare and distilled evidence cover different held-out cases"
        )

    def test_values_are_checked_not_just_shape(self) -> None:
        evidence = self.evidence("distilled")
        evidence["trials"][0]["grade_passed"] = "yes"
        evidence["trials"][1]["final_output"] = None
        self.write(distilled=evidence)
        self.assert_rejects("grade_passed is not a boolean")
        self.assert_rejects("empty final_output")


if __name__ == "__main__":
    unittest.main()
