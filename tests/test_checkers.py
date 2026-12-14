"""Positive and negative unit tests for every skill's deterministic checker.

Per Project 90 rules: 'A check must be able to fail.' Every checker is tested on
both valid reference outputs and realistic small-model failure modes.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl  # noqa: E402


class TestConventionalCommitChecker(unittest.TestCase):
    checker = ROOT / "skills" / "conventional-commit" / "scripts" / "check.py"

    def setUp(self) -> None:
        self.dev = {c["id"]: c for c in load_jsonl(ROOT / "skills" / "conventional-commit" / "evals" / "dev.jsonl")}

    def test_valid_standard_commit_passes(self) -> None:
        case = self.dev["dev-feat-retry"]
        res = run_checker(self.checker, "grade", case, "feat(http): add retry loop on timeout errors")
        self.assertTrue(res.passed, res.output)

    def test_valid_breaking_commit_passes(self) -> None:
        case = self.dev["dev-breaking-drop-v1"]
        msg = "feat(auth)!: remove deprecated login_v1 function\n\nBREAKING CHANGE: login_v1 was removed; use login_v2."
        res = run_checker(self.checker, "grade", case, msg)
        self.assertTrue(res.passed, res.output)

    def test_rejects_markdown_fences(self) -> None:
        case = self.dev["dev-feat-retry"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "```\nfeat(http): add retries\n```", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("markdown code fences", res.output)

    def test_rejects_past_tense_and_period(self) -> None:
        case = self.dev["dev-fix-divzero"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "fix(billing): fixed zero subtotal.", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("past-tense", res.output)
        self.assertIn("period", res.output)

    def test_rejects_wrong_type_for_docs_only_diff(self) -> None:
        case = self.dev["dev-docs-readme"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "chore(readme): update install guide", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("docs", res.output)
        self.assertNotIn("README.md", res.output)

    def test_rejects_breaking_bang_without_footer(self) -> None:
        case = self.dev["dev-breaking-drop-v1"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "feat(auth)!: remove login_v1", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("BREAKING CHANGE:", res.output)

    def test_grade_catches_missing_breaking_flag(self) -> None:
        case = self.dev["dev-breaking-drop-v1"]
        res = run_checker(self.checker, "grade", case, "feat(auth): remove deprecated login_v1")
        self.assertFalse(res.passed)
        self.assertIn("breaking=False", res.output)

    def test_rejects_fix_type_on_breaking_diff_without_hinting_target_types(self) -> None:
        case = self.dev["dev-breaking-drop-v1"]
        res = run_checker(
            self.checker,
            "runtime",
            {"id": case["id"], "input": case["input"]},
            "fix(auth)!: drop login_v1\n\nBREAKING CHANGE: removed login_v1.",
            include_input=True,
        )
        self.assertFalse(res.passed)
        self.assertIn("cannot use type", res.output)
        self.assertNotIn("refactor", res.output.lower())
        self.assertNotIn("login_v1", res.output)

    def test_rejects_file_extension_in_scope(self) -> None:
        case = self.dev["dev-docs-readme"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "docs(readme.md): update install steps", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("file extension", res.output)

    def test_renderer_formats_valid_json_and_rejects_bad_json(self) -> None:
        renderer = ROOT / "skills" / "conventional-commit" / "scripts" / "render.py"
        case = self.dev["dev-breaking-drop-v1"]
        raw = json.dumps(
            {
                "type": "feat",
                "scope": "auth.py",
                "subject": "remove deprecated login_v1 function",
                "breaking": True,
                "breaking_note": "login_v1 removed; use login_v2.",
            }
        )
        ok = run_renderer(renderer, raw, {"id": case["id"], "input": case["input"]})
        self.assertTrue(ok.passed, ok.output)
        self.assertIn("feat(auth)!: remove deprecated login_v1 function", ok.output)
        self.assertIn("BREAKING CHANGE: login_v1 removed; use login_v2.", ok.output)

        bad = run_renderer(renderer, "not json at all")
        self.assertFalse(bad.passed)
        self.assertIn("FIX:", bad.output)


class TestInvoiceExtractChecker(unittest.TestCase):
    checker = ROOT / "skills" / "invoice-extract" / "scripts" / "check.py"

    def setUp(self) -> None:
        self.dev = {c["id"]: c for c in load_jsonl(ROOT / "skills" / "invoice-extract" / "evals" / "dev.jsonl")}

    def test_valid_invoice_passes(self) -> None:
        case = self.dev["dev-us-hardware"]
        good = json.dumps(
            {
                "vendor": "NORTHSTAR TOOLS LLC",
                "invoice_number": "INV-4410",
                "date": "2026-03-14",
                "currency": "USD",
                "items": [
                    {"description": "Hex Bolt Pack", "qty": 2, "unit_price": 14.5, "line_total": 29.0},
                    {"description": "Torque Wrench", "qty": 1, "unit_price": 38.0, "line_total": 38.0},
                ],
                "subtotal": 67.0,
                "tax": 5.36,
                "discount": 0.0,
                "total": 72.36,
            }
        )
        res = run_checker(self.checker, "grade", case, good)
        self.assertTrue(res.passed, res.output)

    def test_rejects_math_mismatch_at_runtime(self) -> None:
        case = self.dev["dev-us-hardware"]
        bad_math = json.dumps(
            {
                "vendor": "NORTHSTAR TOOLS LLC",
                "invoice_number": "INV-4410",
                "date": "2026-03-14",
                "currency": "USD",
                "items": [
                    {"description": "Hex Bolt Pack", "qty": 2, "unit_price": 14.5, "line_total": 29.0},
                    {"description": "Torque Wrench", "qty": 1, "unit_price": 38.0, "line_total": 38.0},
                ],
                "subtotal": 65.0,
                "tax": 5.36,
                "discount": 0.0,
                "total": 72.36,
            }
        )
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, bad_math, include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("Sum of item line_totals", res.output)

    def test_rejects_negative_discount(self) -> None:
        case = self.dev["dev-saas-promo"]
        bad_sign = json.dumps(
            {
                "vendor": "CloudMetrics Inc.",
                "invoice_number": "SUB-9021",
                "date": "2026-04-02",
                "currency": "USD",
                "items": [
                    {"description": "Pro Seat Monthly", "qty": 3, "unit_price": 25.0, "line_total": 75.0},
                    {"description": "Priority Support Add-on", "qty": 1, "unit_price": 40.0, "line_total": 40.0},
                ],
                "subtotal": 115.0,
                "tax": 0.0,
                "discount": -15.0,
                "total": 100.0,
            }
        )
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, bad_sign, include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("discount", res.output)

    def test_rejects_markdown_wrapped_json(self) -> None:
        case = self.dev["dev-coffee-no-inv"]
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, "```json\n{}\n```", include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("markdown code fences", res.output)

    def test_rejects_date_as_invoice_number(self) -> None:
        case = self.dev["dev-coffee-no-inv"]
        bad = json.dumps(
            {
                "vendor": "ALDER STREET ROASTERS",
                "invoice_number": "2026-06-08",
                "date": "2026-06-08",
                "currency": "USD",
                "items": [
                    {"description": "Oat Latte", "qty": 2, "unit_price": 4.75, "line_total": 9.5},
                    {"description": "Almond Croissant", "qty": 1, "unit_price": 3.5, "line_total": 3.5},
                ],
                "subtotal": 13.0,
                "tax": 1.04,
                "discount": 0.0,
                "total": 14.04,
            }
        )
        res = run_checker(self.checker, "runtime", {"id": case["id"], "input": case["input"]}, bad, include_input=True)
        self.assertFalse(res.passed)
        self.assertIn("date, not an invoice ID", res.output)


class TestEveryCheckerCanFail(unittest.TestCase):
    """Gate 5 across the monorepo: no checker may be a rubber stamp.

    Each certified skill's deterministic checker must pass its own reference answer, reject an empty
    answer, and reject a different case's reference answer. This is the P side of P vs NP: the
    verifier has to be able to say no.
    """

    @staticmethod
    def reference(case: dict) -> str | None:
        reference_output = case.get("reference_output")
        if isinstance(reference_output, str) and reference_output.strip():
            return reference_output
        expected = case.get("expected")
        if isinstance(expected, str):
            return expected
        return json.dumps(expected) if expected is not None else None

    def test_reference_passes_empty_and_cross_case_answers_fail(self) -> None:
        skills = sorted(path for path in (ROOT / "skills").iterdir() if path.name != "_template" and (path / "manifest.json").is_file())
        self.assertGreaterEqual(len(skills), 19)
        for skill in skills:
            with self.subTest(skill=skill.name):
                cases = load_jsonl(skill / "evals" / "dev.jsonl")
                checker = skill / "scripts" / "check.py"
                good = self.reference(cases[0])
                self.assertIsNotNone(good, f"{skill.name}: case {cases[0]['id']} has no reference answer")
                passed = run_checker(checker, "grade", cases[0], good)
                self.assertTrue(passed.passed, f"{skill.name}: reference answer failed: {passed.output}")
                empty = run_checker(checker, "grade", cases[0], "")
                self.assertFalse(empty.passed, f"{skill.name}: empty answer passed")
                cross = run_checker(checker, "grade", cases[0], self.reference(cases[1]))
                self.assertFalse(cross.passed, f"{skill.name}: another case's answer passed")


if __name__ == "__main__":
    unittest.main()
