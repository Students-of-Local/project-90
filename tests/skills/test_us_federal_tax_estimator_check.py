import importlib.util
import json
import re
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "us-federal-tax-estimator"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render_mod = _load(SKILL_DIR / "scripts" / "render.py", "us_federal_tax_render")
check_mod = _load(SKILL_DIR / "scripts" / "check.py", "us_federal_tax_check")

DEV_CASES = [json.loads(line) for line in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELDOUT_CASES = [json.loads(line) for line in (SKILL_DIR / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL_CASES = [*DEV_CASES, *HELDOUT_CASES]
FACT_KEYS = ("filing_status", "wages", "other_income", "pretax_deductions", "itemized_deductions", "federal_withheld", "tax_year", "taxpayer_id")


def card_from_case(case, **overrides):
    expected = case["expected"]
    card = {key: expected[key] for key in FACT_KEYS}
    card.update(overrides)
    return json.dumps(card)


def plain_card(**overrides):
    card = {
        "filing_status": "single",
        "wages": 0,
        "other_income": 0,
        "pretax_deductions": 0,
        "itemized_deductions": 0,
        "federal_withheld": 0,
        "tax_year": 2026,
        "taxpayer_id": "TP-TEST-0001",
    }
    card.update(overrides)
    return json.dumps(card)


def rendered(**overrides):
    return json.loads(render_mod.render(plain_card(**overrides)))


def messages_have_no_answer_values(messages, case):
    joined = "\n".join(messages)
    if any(ch.isdigit() for ch in joined):
        return False
    expected = case["expected"]
    for value in (expected["taxpayer_id"], expected["filing_status"], expected["deduction_method"]):
        if re.search(rf"(?<![a-z0-9_]){re.escape(value)}(?![a-z0-9_])", joined, re.IGNORECASE):
            return False
    return True


class TestRendererMath(unittest.TestCase):
    def test_2026_bracket_boundaries_match_rev_proc_tables(self):
        cases = [
            ({"filing_status": "single", "wages": 28500}, 1240.00, 12.0),
            ({"filing_status": "single", "wages": 66500}, 5800.00, 22.0),
            ({"filing_status": "married filing jointly", "wages": 133000}, 11600.00, 22.0),
            ({"filing_status": "head of household", "wages": 225900}, 39207.00, 32.0),
            ({"filing_status": "married filing separately", "wages": 400450}, 103291.75, 37.0),
            ({"filing_status": "single", "wages": 700000}, 209000.25, 37.0),
        ]
        for card, tax, marginal in cases:
            with self.subTest(card=card):
                out = rendered(**card)
                self.assertEqual(out["income_tax"], tax)
                self.assertEqual(out["marginal_rate_pct"], marginal)

    def test_social_security_stops_at_2026_wage_base(self):
        at_cap = rendered(wages=184500)
        over_cap = rendered(wages=250000)
        self.assertEqual(at_cap["social_security_tax"], 11439.00)
        self.assertEqual(over_cap["social_security_tax"], 11439.00)
        self.assertEqual(over_cap["medicare_tax"], 3625.00)

    def test_additional_medicare_thresholds_and_rates(self):
        cases = [
            ("single", 200000, 0.00),
            ("single", 210000, 90.00),
            ("married filing jointly", 250000, 0.00),
            ("married filing jointly", 260000, 90.00),
            ("married filing separately", 125000, 0.00),
            ("married filing separately", 135000, 90.00),
            ("head of household", 200000, 0.00),
            ("head of household", 210000, 90.00),
        ]
        for status, wages, expected in cases:
            with self.subTest(status=status, wages=wages):
                self.assertEqual(rendered(filing_status=status, wages=wages)["additional_medicare_tax"], expected)

    def test_deduction_choice_uses_larger_and_breaks_ties_to_standard(self):
        below = rendered(wages=50000, itemized_deductions=16099)
        above = rendered(wages=50000, itemized_deductions=16100.01)
        tie = rendered(wages=50000, itemized_deductions=16100)
        self.assertEqual((below["deduction_used"], below["deduction_method"]), (16100.00, "standard"))
        self.assertEqual((above["deduction_used"], above["deduction_method"]), (16100.01, "itemized"))
        self.assertEqual((tie["deduction_used"], tie["deduction_method"]), (16100.00, "standard"))

    def test_refund_and_owed_sign_follow_withholding_minus_income_tax(self):
        refund = rendered(wages=100000, federal_withheld=20000)
        owed = rendered(wages=100000, federal_withheld=1000)
        self.assertEqual(refund["income_tax"], 13170.00)
        self.assertEqual(refund["refund_or_owed"], 6830.00)
        self.assertEqual(owed["refund_or_owed"], -12170.00)

    def test_agi_subtracts_pretax_and_taxable_floors_at_zero(self):
        out = rendered(wages=30000, other_income=2000, pretax_deductions=7000)
        self.assertEqual(out["agi"], 25000.00)
        self.assertEqual(out["taxable_income"], 8900.00)
        low = rendered(wages=5000)
        self.assertEqual(low["taxable_income"], 0.00)
        self.assertEqual(low["income_tax"], 0.00)
        self.assertEqual(low["marginal_rate_pct"], 10.0)
        self.assertEqual(low["effective_rate_pct"], 0.00)

    def test_status_aliases_normalize_to_four_canonical_values(self):
        aliases = {
            "single": "single",
            "Single": "single",
            "S": "single",
            "MFJ": "married filing jointly",
            "married filing joint": "married filing jointly",
            "Joint": "married filing jointly",
            "MFS": "married filing separately",
            "Separate": "married filing separately",
            "HOH": "head of household",
            "Head of household": "head of household",
        }
        for alias, canonical in aliases.items():
            with self.subTest(alias=alias):
                self.assertEqual(rendered(filing_status=alias)["filing_status"], canonical)

    def test_renderer_rejects_malformed_and_out_of_scope_cards(self):
        bad_cards = [
            "",
            "{}",
            "not json",
            "[]",
            json.dumps({**json.loads(plain_card()), "wages": -1}),
            json.dumps({key: value for key, value in json.loads(plain_card()).items() if key != "wages"}),
            json.dumps({**json.loads(plain_card()), "extra": 1}),
            json.dumps({**json.loads(plain_card()), "filing_status": "qualifying surviving spouse"}),
            json.dumps({**json.loads(plain_card()), "tax_year": 2025}),
            json.dumps({**json.loads(plain_card()), "wages": "not money"}),
            json.dumps({**json.loads(plain_card()), "wages": 100, "pretax_deductions": 101}),
            json.dumps({**json.loads(plain_card()), "taxpayer_id": ""}),
            "```json\n" + plain_card() + "\n```",
        ]
        for raw in bad_cards:
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(render_mod.CardError) as caught:
                    render_mod.render(raw)
                self.assertTrue(caught.exception.fixes)
                self.assertTrue(all(line.startswith("FIX: ") for line in caught.exception.fixes))


class TestChecker(unittest.TestCase):
    def test_every_case_renders_and_passes_both_phases(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                output = render_mod.render(card_from_case(case))
                self.assertEqual(json.loads(output), case["expected"])
                self.assertEqual(check_mod.check_runtime(case["input"], output), [])
                self.assertEqual(check_mod.check_grade(case, output), [])

    def test_expected_values_are_grounded_in_the_brief(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                facts = check_mod.parse_brief(case["input"])
                recomputed = check_mod.compute(facts)
                for key, value in recomputed.items():
                    self.assertEqual(check_mod._dec_number(case["expected"][key]), check_mod._dec_number(value), key)

    def test_runtime_rejects_wrong_fact_with_rule_only_lines(self):
        case = DEV_CASES[0]
        output = render_mod.render(card_from_case(case))
        data = json.loads(output)
        data["wages"] = data["wages"] + 1000
        messages = check_mod.check_runtime(case["input"], json.dumps(data))
        self.assertTrue(messages)
        self.assertTrue(all(line.startswith("FIX: ") for line in messages))
        self.assertTrue(messages_have_no_answer_values(messages, case))

    def test_runtime_rejects_wrong_computed_field(self):
        case = DEV_CASES[1]
        data = json.loads(render_mod.render(card_from_case(case)))
        data["income_tax"] = data["income_tax"] + 1
        messages = check_mod.check_runtime(case["input"], json.dumps(data))
        self.assertTrue(any("income_tax" in line for line in messages))
        self.assertTrue(messages_have_no_answer_values(messages, case))

    def test_runtime_rejects_another_cases_output(self):
        first, second = DEV_CASES[0], DEV_CASES[1]
        messages = check_mod.check_runtime(first["input"], render_mod.render(card_from_case(second)))
        self.assertTrue(messages)
        self.assertTrue(all(line.startswith("FIX: ") for line in messages))
        self.assertTrue(messages_have_no_answer_values(messages, first))

    def test_runtime_rejects_fixed_bad_outputs_identically(self):
        outputs = ["", "{}", "P90_BOGUS_PROBE", json.dumps({"x": "y"})]
        for output in outputs:
            with self.subTest(output=output):
                first = DEV_CASES[0]
                second = HELDOUT_CASES[0]
                messages = check_mod.check_runtime(first["input"], output)
                self.assertTrue(messages)
                self.assertTrue(all(line.startswith("FIX: ") for line in messages))
                self.assertFalse(any(ch.isdigit() for ch in "\n".join(messages)))
                self.assertEqual(messages, check_mod.check_runtime(second["input"], output))

    def test_grade_rejects_mutated_expected(self):
        case = DEV_CASES[0]
        output = render_mod.render(card_from_case(case))
        mutated = json.loads(json.dumps(case))
        mutated["expected"]["income_tax"] = mutated["expected"]["income_tax"] + 1
        messages = check_mod.check_grade(mutated, output)
        self.assertTrue(any(line.startswith("FAIL: ") for line in messages))

    def test_brief_errors_are_explicit(self):
        valid = DEV_CASES[0]["input"]
        cases = [
            valid.replace("Wages: ", "Pay: "),
            valid.replace("Filing status: single", "Filing status: domestic partnership"),
            valid.replace("Tax year: 2026", "Tax year: 2025"),
            valid.replace("Wages: ", "Wages: 1\nWages: "),
        ]
        for text in cases:
            with self.subTest(text=text[:40]):
                with self.assertRaises(check_mod.BriefError):
                    check_mod.parse_brief(text)


class TestEvalData(unittest.TestCase):
    def test_split_sizes_and_distinct_ids_and_inputs(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 18)
        ids = [case["id"] for case in ALL_CASES]
        self.assertEqual(len(ids), len(set(ids)))
        inputs = [case["input"] for case in ALL_CASES]
        self.assertEqual(len(inputs), len(set(inputs)))

    def test_both_splits_cover_required_shapes(self):
        for name, cases in (("dev", DEV_CASES), ("heldout", HELDOUT_CASES)):
            with self.subTest(split=name):
                statuses = {case["expected"]["filing_status"] for case in cases}
                self.assertEqual(len(statuses), 4, statuses)
                methods = {case["expected"]["deduction_method"] for case in cases}
                self.assertEqual(methods, {"standard", "itemized"})
                refunds = [case["expected"]["refund_or_owed"] for case in cases]
                self.assertTrue(any(value > 0 for value in refunds))
                self.assertTrue(any(value < 0 for value in refunds))
                self.assertTrue(any(case["expected"]["additional_medicare_tax"] > 0 for case in cases))
                self.assertTrue(any(case["expected"]["wages"] >= 184500 for case in cases))

    def test_invariants_hold_on_every_case(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                expected = case["expected"]
                self.assertLessEqual(expected["effective_rate_pct"], expected["marginal_rate_pct"])
                self.assertLessEqual(
                    check_mod._dec_number(expected["social_security_tax"]),
                    check_mod._dec_number(11439),
                )
                self.assertEqual(
                    check_mod._dec_number(expected["refund_or_owed"]),
                    check_mod._dec_number(expected["federal_withheld"] - expected["income_tax"]),
                )
                self.assertEqual(
                    check_mod._dec_number(expected["total_tax"]),
                    check_mod._dec_number(expected["income_tax"] + expected["fica_tax"]),
                )
                self.assertEqual(
                    check_mod._dec_number(expected["fica_tax"]),
                    check_mod._dec_number(expected["social_security_tax"] + expected["medicare_tax"] + expected["additional_medicare_tax"]),
                )

    def test_no_heldout_answer_appears_in_skill_md(self):
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for case in HELDOUT_CASES:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["expected"]["taxpayer_id"], skill_text)
                for key in ("wages", "agi", "income_tax", "total_tax", "refund_or_owed"):
                    value = case["expected"][key]
                    if abs(value) >= 100:
                        self.assertNotIn(f"{value:.2f}", skill_text)


if __name__ == "__main__":
    unittest.main()
