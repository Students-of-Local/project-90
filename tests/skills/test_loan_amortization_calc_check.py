"""Unit tests for the loan-amortization-calc renderer and checker.

Proves the brief -> card -> canonical output chain for every shipped eval case, the exact
payment math (formula, zero percent, extra principal), the year/month term conversion, and
that the runtime and grade layers reject malformed, inconsistent, and wrong answers.
"""

import importlib.util
import json
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "loan-amortization-calc"
SCRIPTS = SKILL / "scripts"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("loan_amortization_calc_render", SCRIPTS / "render.py")
CHECK = _load("loan_amortization_calc_check", SCRIPTS / "check.py")

render_card = RENDER.render_card
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _cases(name):
    path = SKILL / "evals" / f"{name}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _card_from_brief(brief):
    """Read the six labeled values back out of a brief, the way the student model must."""
    principal = re.search(r"(?:Original principal|Amount financed|Principal): \$([\d,]+\.\d{2})", brief)
    rate = re.search(r"Annual interest rate: ([\d.]+)%", brief)
    term = re.search(r"(?:Loan term|Term): (\d+) (years|months)", brief)
    extra = re.search(r"Extra principal per month: (none|\$[\d,.]+)", brief)
    start = re.search(r"(?:First payment month|Scheduled first payment): (\d{4}-\d{2})", brief)
    loan_id = re.search(r"Loan ID: (\S+)", brief)
    assert principal and rate and term and extra and start and loan_id, brief
    extra_text = extra.group(1)
    return {
        "loan_id": loan_id.group(1),
        "principal": principal.group(1).replace(",", ""),
        "annual_rate_pct": float(rate.group(1)),
        "term_value": int(term.group(1)),
        "term_unit": term.group(2),
        "extra_monthly": 0 if extra_text == "none" else float(extra_text.replace("$", "").replace(",", "")),
        "start_month": start.group(1),
    }


def _render(card):
    text, fixes = render_card(json.dumps(card))
    assert not fixes, fixes
    return json.loads(text)


MORTGAGE_CARD = {
    "loan_id": "TEST-30Y",
    "principal": 248500,
    "annual_rate_pct": 6.25,
    "term_value": 30,
    "term_unit": "years",
    "extra_monthly": 0,
    "start_month": "2026-03",
}


class EvalChainTests(unittest.TestCase):
    def test_every_brief_renders_its_shipped_expected_card(self):
        for split in ("dev", "heldout"):
            for case in _cases(split):
                with self.subTest(case=case["id"]):
                    card = _card_from_brief(case["input"])
                    self.assertEqual(_render(card), case["expected"])

    def test_every_expected_passes_runtime_and_grade(self):
        for split in ("dev", "heldout"):
            for case in _cases(split):
                output = json.dumps(case["expected"])
                with self.subTest(case=case["id"]):
                    self.assertEqual(check_runtime(str(case["input"]), output), [])
                    self.assertEqual(check_grade(case, output), [])


class RenderMathTests(unittest.TestCase):
    def test_level_payment_matches_the_standard_mortgage_payment(self):
        out = _render(MORTGAGE_CARD)
        self.assertEqual(out["term_months"], 360)
        self.assertEqual(out["monthly_payment"], 1530.06)
        self.assertEqual(out["first_month_interest"], 1294.27)
        self.assertEqual(out["first_month_principal"], 235.79)
        self.assertAlmostEqual(
            out["first_month_interest"] + out["first_month_principal"], out["monthly_payment"], places=2
        )

    def test_zero_apr_loan_pays_principal_only(self):
        out = _render({**MORTGAGE_CARD, "principal": 2400, "annual_rate_pct": 0,
                       "term_value": 12, "term_unit": "months"})
        self.assertEqual(out["monthly_payment"], 200.0)
        self.assertEqual(out["baseline_total_interest"], 0.0)
        self.assertEqual(out["actual_total_interest"], 0.0)
        self.assertEqual(out["first_month_interest"], 0.0)
        self.assertEqual(out["first_month_principal"], 200.0)
        self.assertEqual(out["actual_months"], 12)

    def test_years_and_months_units_give_the_same_loan(self):
        by_years = _render({**MORTGAGE_CARD, "term_value": 15, "term_unit": "years"})
        by_months = _render({**MORTGAGE_CARD, "term_value": 180, "term_unit": "months"})
        self.assertEqual(by_years, by_months)
        self.assertEqual(by_years["term_months"], 180)

    def test_extra_principal_saves_interest_and_months(self):
        baseline = _render({**MORTGAGE_CARD, "principal": 415000, "annual_rate_pct": 6.75,
                            "extra_monthly": 0, "start_month": "2026-04"})
        accelerated = _render({**MORTGAGE_CARD, "principal": 415000, "annual_rate_pct": 6.75,
                               "extra_monthly": 250, "start_month": "2026-04"})
        self.assertEqual(accelerated["monthly_payment"], baseline["monthly_payment"])
        self.assertLess(accelerated["actual_months"], baseline["actual_months"])
        self.assertGreater(accelerated["interest_saved"], 0)
        self.assertEqual(
            accelerated["months_saved"],
            baseline["actual_months"] - accelerated["actual_months"],
        )
        self.assertLess(accelerated["payoff_month"], baseline["payoff_month"])

    def test_payoff_month_counts_from_the_first_payment_month(self):
        out = _render({**MORTGAGE_CARD, "term_value": 1, "term_unit": "months"})
        self.assertEqual(out["actual_months"], 1)
        self.assertEqual(out["payoff_month"], "2026-03")

    def test_renderer_accepts_decorated_numbers_and_month_names(self):
        out = _render({**MORTGAGE_CARD, "principal": "$1,250.00", "annual_rate_pct": "6.25%",
                       "start_month": "March 2026"})
        self.assertEqual(out["principal"], 1250.0)
        self.assertEqual(out["annual_rate_pct"], 6.25)
        self.assertEqual(out["payoff_month"], "2056-02")


class RenderRejectTests(unittest.TestCase):
    def test_rejects_empty_malformed_and_wrapped_output(self):
        for bad in ("", "   ", "<<<MALFORMED>>>", "{not json}", "[]", '```json\n{}\n```',
                    'Here is the card {}', '{"loan_id": "X"}'):
            with self.subTest(bad=bad):
                text, fixes = render_card(bad)
                self.assertIsNone(text)
                self.assertTrue(fixes)
                self.assertTrue(all(line.startswith("FIX:") for line in fixes))

    def test_rejects_bad_field_values(self):
        cases = [
            {"start_month": "alpha-1"},
            {"start_month": "2026-13"},
            {"principal": -5},
            {"principal": 0},
            {"annual_rate_pct": 75},
            {"term_unit": "fortnights"},
            {"term_value": 1.5},
            {"term_value": 0},
            {"extra_monthly": -10},
            {"loan_id": "   "},
        ]
        for override in cases:
            with self.subTest(override=override):
                text, fixes = render_card(json.dumps({**MORTGAGE_CARD, **override}))
                self.assertIsNone(text)
                self.assertTrue(fixes)

    def test_rejects_extra_and_missing_keys(self):
        card = dict(MORTGAGE_CARD)
        card["apr"] = 6.25
        text, fixes = render_card(json.dumps(card))
        self.assertIsNone(text)
        self.assertTrue(any("unexpected" in line.lower() for line in fixes))

        card = dict(MORTGAGE_CARD)
        del card["extra_monthly"]
        text, fixes = render_card(json.dumps(card))
        self.assertIsNone(text)
        self.assertTrue(any("extra_monthly" in line for line in fixes))


class RuntimeCheckTests(unittest.TestCase):
    def setUp(self):
        self.case = _cases("dev")[0]
        self.output = json.dumps(self.case["expected"])
        self.input_text = str(self.case["input"])

    def test_rejects_empty_fenced_and_wrong_shape(self):
        for bad in ("", "{}", "P90_BOGUS", '"text"', "[]", "```\n{}\n```"):
            with self.subTest(bad=bad):
                self.assertTrue(check_runtime(self.input_text, bad))

    def test_rejects_extra_and_missing_keys(self):
        data = json.loads(self.output)
        data["apr"] = 6.25
        self.assertTrue(check_runtime(self.input_text, json.dumps(data)))

        data = json.loads(self.output)
        del data["final_payment"]
        self.assertTrue(check_runtime(self.input_text, json.dumps(data)))

    def test_rejects_inconsistent_amortization_invariants(self):
        breakages = [
            {"actual_months": 361},
            {"months_saved": 5},
            {"interest_saved": 1.0},
            {"actual_total_interest": 400000.0},
            {"first_month_principal": 1.0},
            {"payoff_month": "2056-2"},
            {"monthly_payment": 0},
            {"term_months": 0},
        ]
        for override in breakages:
            with self.subTest(override=override):
                data = {**self.case["expected"], **override}
                self.assertTrue(check_runtime(self.input_text, json.dumps(data)))

    def test_zero_apr_loan_with_interest_is_rejected(self):
        data = json.loads(self.output)
        data["annual_rate_pct"] = 0
        self.assertTrue(check_runtime(self.input_text, json.dumps(data)))

    def test_accepts_the_canonical_output(self):
        self.assertEqual(check_runtime(self.input_text, self.output), [])

    def test_diagnostics_move_with_the_failing_rule_not_the_case(self):
        other = _cases("heldout")[0]
        first = check_runtime(self.input_text, "{}")
        second = check_runtime(str(other["input"]), "{}")
        self.assertEqual(first, second)


class GradeTests(unittest.TestCase):
    def setUp(self):
        self.case = _cases("dev")[0]
        self.output = json.dumps(self.case["expected"])

    def test_accepts_the_exact_expected_output(self):
        self.assertEqual(check_grade(self.case, self.output), [])

    def test_rejects_one_cent_off(self):
        data = json.loads(self.output)
        data["monthly_payment"] = round(data["monthly_payment"] + 0.01, 2)
        self.assertTrue(check_grade(self.case, json.dumps(data)))

    def test_rejects_another_cases_correct_answer(self):
        peer = _cases("heldout")[0]["expected"]
        self.assertTrue(check_grade(self.case, json.dumps(peer)))

    def test_rejects_swapped_identity_fields(self):
        data = json.loads(self.output)
        data["loan_id"] = "MH-9999"
        self.assertTrue(check_grade(self.case, json.dumps(data)))

        data = json.loads(self.output)
        data["payoff_month"] = "1999-01"
        self.assertTrue(check_grade(self.case, json.dumps(data)))


if __name__ == "__main__":
    unittest.main()
