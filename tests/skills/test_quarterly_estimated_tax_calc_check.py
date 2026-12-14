"""Unit tests for the quarterly-estimated-tax-calc renderer and checker.

Proves every dev and held-out brief round-trips through the renderer to its expected card,
that the safe-harbor, de minimis, high-earner, tie, and withholding rules hold, that the
four IRS dates roll weekends to Monday, that the odd cents land on Q1, and that realistic
broken or wrong artifacts fail the runtime and grade layers.
"""

import importlib.util
import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "quarterly-estimated-tax-calc"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("quarterly_estimated_tax_calc_render", SCRIPTS / "render.py")
CHECK = _load("quarterly_estimated_tax_calc_check", SCRIPTS / "check.py")

render = RENDER.render_card_json
compute = RENDER.compute_payload
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _brief_value(text, label):
    prefix = label.lower() + ":"
    for line in text.splitlines():
        if line.strip().lower().startswith(prefix):
            return line.split(":", 1)[1].strip()
    return None


def _number(text):
    value = text.replace("$", "").replace(",", "").strip()
    return int(value) if "." not in value else float(value)


def _card_from_brief(text):
    card = {
        "taxpayer_id": _brief_value(text, "Taxpayer ID"),
        "tax_year": _number(_brief_value(text, "Tax year")),
        "filing_status": _brief_value(text, "Filing status").strip().lower(),
        "prior_year_agi": _number(_brief_value(text, "Prior-year AGI")),
        "prior_year_tax": _number(_brief_value(text, "Prior-year tax")),
        "current_year_est_tax": _number(_brief_value(text, "Current-year estimated tax")),
    }
    withholding = _brief_value(text, "Current-year withholding")
    if withholding is not None:
        card["current_year_withholding"] = _number(withholding)
    return card


def _d(value):
    return Decimal(str(value))


def _compute(status="single", year=2026, agi=118400, prior=21350, est=26400, wh=9800):
    return compute(
        "TP-26-0147",
        year,
        status,
        _d(agi),
        _d(prior),
        _d(est),
        _d(wh),
    )


def _artifact(payload):
    return json.dumps(payload, ensure_ascii=False)


class RoundTripTests(unittest.TestCase):
    def test_dev_briefs_round_trip_to_expected(self):
        for case in DEV_CASES:
            rendered, fixes = render(json.dumps(_card_from_brief(case["input"])))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])

    def test_heldout_briefs_round_trip_to_expected(self):
        for case in HELDOUT_CASES:
            rendered, fixes = render(json.dumps(_card_from_brief(case["input"])))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])

    def test_every_expected_passes_runtime_and_grade(self):
        for case in ALL_CASES:
            output = _artifact(case["expected"])
            self.assertEqual(check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(check_grade(case, output), [], case["id"])

    def test_split_sizes_are_ten_and_eighteen(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 18)
        self.assertEqual(len({c["id"] for c in ALL_CASES}), 28)
        self.assertEqual(len({c["input"] for c in ALL_CASES}), 28)


class SafeHarborTests(unittest.TestCase):
    def test_single_at_150k_stays_100_percent(self):
        payload = _compute(agi=150000, prior=20000, est=24000, wh=0)
        self.assertEqual(payload["prior_year_multiplier_pct"], 100)
        self.assertEqual(payload["safe_harbor_basis"], "prior_100")

    def test_single_above_150k_is_110_percent(self):
        payload = _compute(agi=150001, prior=20000, est=24000, wh=0)
        self.assertEqual(payload["prior_year_multiplier_pct"], 110)
        self.assertEqual(payload["required_annual_payment"], 21600.0)
        self.assertEqual(payload["safe_harbor_basis"], "current_90")

    def test_mfs_at_75k_stays_100_percent(self):
        payload = _compute(status="mfs", agi=75000, prior=9870, est=12400, wh=750)
        self.assertEqual(payload["prior_year_multiplier_pct"], 100)
        self.assertEqual(payload["safe_harbor_basis"], "prior_100")

    def test_mfs_above_75k_is_110_percent(self):
        payload = _compute(status="mfs", agi=75001, prior=14000, est=20000, wh=5000)
        self.assertEqual(payload["prior_year_multiplier_pct"], 110)
        self.assertEqual(payload["required_annual_payment"], 15400.0)
        self.assertEqual(payload["safe_harbor_basis"], "prior_110")

    def test_current_year_90_percent_wins(self):
        payload = _compute(agi=152000, prior=22333.33, est=24000, wh=10000.11)
        self.assertEqual(payload["safe_harbor_basis"], "current_90")
        self.assertEqual(payload["required_annual_payment"], 21600.0)
        self.assertEqual(payload["net_estimated_due"], 11599.89)

    def test_prior_year_wins(self):
        payload = _compute(agi=118400, prior=21350, est=26400, wh=9800)
        self.assertEqual(payload["safe_harbor_basis"], "prior_100")
        self.assertEqual(payload["required_annual_payment"], 21350.0)
        self.assertEqual(payload["net_estimated_due"], 11550.0)

    def test_exact_tie_prefers_current_90(self):
        payload = _compute(agi=100000, prior=18000, est=20000, wh=3000)
        self.assertEqual(payload["required_annual_payment"], 18000.0)
        self.assertEqual(payload["safe_harbor_basis"], "current_90")

    def test_exempt_at_999_99(self):
        payload = _compute(prior=6000, est=10000, wh=9000.01)
        self.assertFalse(payload["estimated_tax_required"])
        self.assertEqual(payload["safe_harbor_basis"], "exempt_under_1000")
        self.assertEqual(payload["net_estimated_due"], 0.0)
        self.assertEqual(payload["required_annual_payment"], 6000.0)

    def test_exactly_1000_is_not_exempt(self):
        payload = _compute(est=9000, wh=8000, prior=8000)
        self.assertTrue(payload["estimated_tax_required"])
        self.assertEqual(payload["safe_harbor_basis"], "prior_100")
        self.assertEqual(payload["net_estimated_due"], 0.0)

    def test_withholding_above_safe_harbor_floors_at_zero(self):
        payload = _compute(status="mfj", agi=90000, prior=12000, est=11000, wh=9950)
        self.assertTrue(payload["estimated_tax_required"])
        self.assertEqual(payload["safe_harbor_basis"], "current_90")
        self.assertEqual(payload["net_estimated_due"], 0.0)
        self.assertEqual([item["amount"] for item in payload["installments"]], [0.0, 0.0, 0.0, 0.0])

    def test_status_does_not_change_the_150k_threshold_for_hoh(self):
        payload = _compute(status="hoh", agi=160000, prior=24000, est=25000, wh=10333)
        self.assertEqual(payload["prior_year_multiplier_pct"], 110)
        self.assertEqual(payload["required_annual_payment"], 22500.0)


class InstallmentTests(unittest.TestCase):
    def test_2026_dates_have_no_weekend_roll(self):
        dates = [item["due_date"] for item in _compute(year=2026)["installments"]]
        self.assertEqual(dates, ["2026-04-15", "2026-06-15", "2026-09-15", "2027-01-15"])

    def test_2027_january_rolls_saturday_to_monday(self):
        dates = [item["due_date"] for item in _compute(year=2027)["installments"]]
        self.assertEqual(dates[-1], "2028-01-17")

    def test_2028_april_rolls_saturday_to_monday(self):
        dates = [item["due_date"] for item in _compute(year=2028)["installments"]]
        self.assertEqual(dates[0], "2028-04-17")
        self.assertEqual(dates[-1], "2029-01-15")

    def test_every_due_date_is_a_weekday(self):
        for year in range(2026, 2031):
            for item in _compute(year=year)["installments"]:
                day = date.fromisoformat(item["due_date"])
                self.assertLess(day.weekday(), 5, (year, item["due_date"]))
                self.assertIn(day.month, (1, 4, 6, 9))
                self.assertIn(day.day, (15, 16, 17))

    def test_quarters_are_ordered_and_balanced(self):
        for case in ALL_CASES:
            installments = case["expected"]["installments"]
            self.assertEqual([item["quarter"] for item in installments], ["Q1", "Q2", "Q3", "Q4"])
            self.assertEqual(sum(_d(item["amount"]) for item in installments), _d(case["expected"]["net_estimated_due"]))

    def test_one_cent_remainder_goes_to_q1(self):
        payload = _compute(agi=152000, prior=22333.33, est=24000, wh=10000.11)
        amounts = [item["amount"] for item in payload["installments"]]
        self.assertEqual(amounts, [2899.98, 2899.97, 2899.97, 2899.97])
        self.assertEqual(sum(_d(a) for a in amounts), _d(payload["net_estimated_due"]))

    def test_two_and_three_cent_remainders_go_to_q1(self):
        for wh, want_q1 in ((10000, 2900.0), (9999.98, 2900.02), (9999.97, 2900.03)):
            payload = _compute(agi=152000, prior=22333.33, est=24000, wh=wh)
            amounts = [item["amount"] for item in payload["installments"]]
            self.assertEqual(amounts, [want_q1, 2900.0, 2900.0, 2900.0])
            self.assertEqual(sum(_d(a) for a in amounts), _d(payload["net_estimated_due"]))

    def test_three_cent_remainder(self):
        payload = compute("TP-1", 2026, "single", _d(100000), _d(10000), _d(10000.03), _d(0))
        self.assertTrue(payload["estimated_tax_required"])
        self.assertEqual(payload["net_estimated_due"], 9000.03)
        self.assertEqual([item["amount"] for item in payload["installments"]], [2250.03, 2250.0, 2250.0, 2250.0])


class RendererValidationTests(unittest.TestCase):
    BASE = {
        "taxpayer_id": "TP-26-0147",
        "tax_year": 2026,
        "filing_status": "single",
        "prior_year_agi": 118400,
        "prior_year_tax": 21350,
        "current_year_est_tax": 26400,
        "current_year_withholding": 9800,
    }

    def _render(self, **overrides):
        card = dict(self.BASE)
        card.update(overrides)
        return render(json.dumps(card))

    def test_currency_text_and_commas_are_accepted(self):
        rendered, fixes = self._render(prior_year_agi="$118,400.00", prior_year_tax="21,350")
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["required_annual_payment"], 21350.0)

    def test_status_aliases_are_normalized(self):
        for raw, want in (("MFJ", "mfj"), ("married filing jointly", "mfj"),
                          ("Married Filing Separately", "mfs"), ("Head of Household", "hoh")):
            rendered, fixes = self._render(filing_status=raw)
            self.assertEqual(fixes, [], raw)
            self.assertEqual(json.loads(rendered)["tax_year"], 2026)

    def test_missing_withholding_defaults_to_zero(self):
        card = dict(self.BASE)
        del card["current_year_withholding"]
        rendered, fixes = render(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["net_estimated_due"], 21350.0)

    def test_taxpayer_id_is_kept_verbatim(self):
        rendered, fixes = self._render(taxpayer_id="tp/26-0147-A")
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["taxpayer_id"], "tp/26-0147-A")

    def test_empty_and_brace_only_input_are_rejected(self):
        for raw in ("", "   ", "{}"):
            rendered, fixes = render(raw)
            self.assertIsNone(rendered)
            self.assertTrue(fixes)

    def test_fenced_card_is_rejected(self):
        rendered, fixes = render("```json\n" + json.dumps(self.BASE) + "\n```")
        self.assertIsNone(rendered)
        self.assertTrue(any("fences" in fix for fix in fixes))

    def test_extra_and_missing_keys_are_rejected(self):
        extra = dict(self.BASE, installments=[])
        rendered, fixes = render(json.dumps(extra))
        self.assertIsNone(rendered)
        self.assertTrue(any("unexpected" in fix.lower() for fix in fixes))

        missing = dict(self.BASE)
        del missing["prior_year_tax"]
        rendered, fixes = render(json.dumps(missing))
        self.assertIsNone(rendered)
        self.assertTrue(any("prior_year_tax" in fix for fix in fixes))

    def test_bad_status_is_rejected(self):
        rendered, fixes = self._render(filing_status="qualifying_widow")
        self.assertIsNone(rendered)
        self.assertTrue(any("filing_status" in fix for fix in fixes))

    def test_negative_and_sub_cent_money_are_rejected(self):
        rendered, fixes = self._render(prior_year_tax=-1)
        self.assertIsNone(rendered)
        self.assertTrue(any("prior_year_tax" in fix for fix in fixes))

        rendered, fixes = self._render(prior_year_tax="21350.001")
        self.assertIsNone(rendered)
        self.assertTrue(any("cent" in fix for fix in fixes))

    def test_implausible_tax_year_is_rejected(self):
        rendered, fixes = self._render(tax_year=1800)
        self.assertIsNone(rendered)
        self.assertTrue(any("tax_year" in fix for fix in fixes))

    def test_non_object_json_is_rejected(self):
        rendered, fixes = render(json.dumps([self.BASE]))
        self.assertIsNone(rendered)
        self.assertTrue(any("object" in fix for fix in fixes))


class RuntimeTests(unittest.TestCase):
    CASE = DEV_CASES[0]
    OUTPUT = _artifact(CASE["expected"])

    def _broken(self, **changes):
        payload = json.loads(self.OUTPUT)
        payload.update(changes)
        return _artifact(payload)

    def test_valid_artifact_passes(self):
        self.assertEqual(check_runtime(self.CASE["input"], self.OUTPUT), [])

    def test_empty_fenced_prose_and_brace_only_fail(self):
        for raw in ("", "```\n" + self.OUTPUT + "\n```", "Card: " + self.OUTPUT, "{}"):
            self.assertTrue(check_runtime(self.CASE["input"], raw), raw)

    def test_missing_and_extra_keys_fail(self):
        payload = json.loads(self.OUTPUT)
        del payload["net_estimated_due"]
        self.assertTrue(any("net_estimated_due" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        self.assertTrue(any("unexpected" in err.lower() for err in check_runtime(self.CASE["input"], self._broken(extra=1))))

    def test_amount_sum_must_equal_net(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][3]["amount"] = 2887.49
        errors = check_runtime(self.CASE["input"], _artifact(payload))
        self.assertTrue(any("add up" in err for err in errors))

    def test_q1_may_hold_only_the_remainder(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][0]["amount"] = 2887.55
        errors = check_runtime(self.CASE["input"], _artifact(payload))
        self.assertTrue(any("Q1" in err or "three cents" in err for err in errors))

    def test_weekend_due_date_fails(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][3]["due_date"] = "2027-01-16"
        errors = check_runtime(self.CASE["input"], _artifact(payload))
        self.assertTrue(any("weekday" in err for err in errors))

    def test_wrong_quarter_order_fails(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][0]["quarter"] = "Q2"
        errors = check_runtime(self.CASE["input"], _artifact(payload))
        self.assertTrue(any("Q1" in err for err in errors))

    def test_unknown_basis_and_multiplier_fail(self):
        self.assertTrue(check_runtime(self.CASE["input"], self._broken(safe_harbor_basis="prior_120")))
        self.assertTrue(check_runtime(self.CASE["input"], self._broken(prior_year_multiplier_pct=105)))
        self.assertTrue(check_runtime(self.CASE["input"], self._broken(estimated_tax_required="yes")))

    def test_peer_case_answer_fails(self):
        peer = HELDOUT_CASES[0]
        self.assertTrue(check_runtime(self.CASE["input"], _artifact(peer["expected"])))

    def test_each_grounded_value_is_checked(self):
        payload = json.loads(self.OUTPUT)
        payload["taxpayer_id"] = "TP-26-9999"
        self.assertTrue(any("taxpayer_id" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        payload = json.loads(self.OUTPUT)
        payload["tax_year"] = 2027
        self.assertTrue(any("tax_year" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        payload = json.loads(self.OUTPUT)
        payload["prior_year_multiplier_pct"] = 110
        self.assertTrue(any("multiplier" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        payload = json.loads(self.OUTPUT)
        payload["safe_harbor_basis"] = "current_90"
        self.assertTrue(any("basis" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        payload = json.loads(self.OUTPUT)
        payload["required_annual_payment"] = 23760.0
        self.assertTrue(any("required_annual_payment" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))
        payload = json.loads(self.OUTPUT)
        payload["net_estimated_due"] = 11000.0
        self.assertTrue(any("net_estimated_due" in err for err in check_runtime(self.CASE["input"], _artifact(payload))))

    def test_exempt_flag_flip_fails(self):
        case = next(c for c in DEV_CASES if c["expected"]["safe_harbor_basis"] == "exempt_under_1000")
        payload = json.loads(_artifact(case["expected"]))
        payload["estimated_tax_required"] = True
        errors = check_runtime(case["input"], _artifact(payload))
        self.assertTrue(any("de minimis" in err for err in errors))

    def test_due_date_mismatch_is_grounded(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][1]["due_date"] = "2026-06-16"
        errors = check_runtime(self.CASE["input"], _artifact(payload))
        self.assertTrue(any("IRS due dates" in err for err in errors))


class GradeTests(unittest.TestCase):
    CASE = DEV_CASES[0]
    OUTPUT = _artifact(CASE["expected"])

    def _broken(self, **changes):
        payload = json.loads(self.OUTPUT)
        payload.update(changes)
        return _artifact(payload)

    def test_exact_answer_passes(self):
        self.assertEqual(check_grade(self.CASE, self.OUTPUT), [])

    def test_trailing_newline_passes(self):
        self.assertEqual(check_grade(self.CASE, self.OUTPUT + "\n"), [])

    def test_another_cases_answer_fails(self):
        self.assertTrue(check_grade(self.CASE, _artifact(HELDOUT_CASES[0]["expected"])))

    def test_wrong_expected_amount_fails(self):
        case = dict(self.CASE)
        case["expected"] = dict(self.CASE["expected"], net_estimated_due=11550.01)
        errors = check_grade(case, self.OUTPUT)
        self.assertTrue(any(err.startswith("FAIL") and "net_estimated_due" in err for err in errors))

    def test_wrong_installment_amount_fails(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][2]["amount"] = 2887.45
        payload["installments"][3]["amount"] = 2887.5
        errors = check_grade(self.CASE, _artifact(payload))
        self.assertTrue(errors)
        self.assertTrue(any("installment" in err for err in errors))

    def test_missing_and_extra_fields_fail(self):
        payload = json.loads(self.OUTPUT)
        del payload["installments"]
        self.assertTrue(check_grade(self.CASE, _artifact(payload)))
        self.assertTrue(check_grade(self.CASE, self._broken(extra_key=True)))

    def test_wrong_due_date_and_taxpayer_fail(self):
        payload = json.loads(self.OUTPUT)
        payload["installments"][0]["due_date"] = "2026-04-16"
        self.assertTrue(check_grade(self.CASE, _artifact(payload)))
        self.assertTrue(check_grade(self.CASE, self._broken(taxpayer_id="TP-26-0000")))

    def test_malformed_output_fails(self):
        self.assertTrue(check_grade(self.CASE, "<html>no card</html>"))


if __name__ == "__main__":
    unittest.main()
