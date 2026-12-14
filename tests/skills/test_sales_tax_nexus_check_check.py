"""Unit tests for the sales-tax-nexus-check renderer and checker.

Proves every dev and held-out brief round-trips through the renderer to its expected card,
that the pinned threshold table, physical and economic nexus, the nexus basis labels, the
buyer exemption, the sales percentage, ROUND_HALF_UP tax rounding, and the order total hold,
and that realistic broken or wrong artifacts fail the runtime and grade layers.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "sales-tax-nexus-check"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("sales_tax_nexus_check_render", SCRIPTS / "render.py")
CHECK = _load("sales_tax_nexus_check_check", SCRIPTS / "check.py")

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


def _flag(text):
    return text.strip().lower() in ("yes", "true")


def _card_from_brief(text):
    card = {
        "seller_id": _brief_value(text, "Seller ID"),
        "state": _brief_value(text, "State"),
        "trailing_12m_sales": _number(_brief_value(text, "Trailing 12-month sales")),
        "trailing_12m_transactions": _number(_brief_value(text, "Trailing 12-month transactions")),
        "order_subtotal": _number(_brief_value(text, "Order subtotal")),
        "has_physical_presence": _flag(_brief_value(text, "Physical presence")),
    }
    exempt = _brief_value(text, "Buyer exempt")
    if exempt is not None:
        card["buyer_exempt"] = _flag(exempt)
    return card


def _card(**overrides):
    card = {
        "seller_id": "SLR-26-0147",
        "state": "CA",
        "trailing_12m_sales": 620000.0,
        "trailing_12m_transactions": 1800,
        "order_subtotal": 250.0,
        "has_physical_presence": False,
        "buyer_exempt": False,
    }
    card.update(overrides)
    return card


def _payload(**overrides):
    rendered, fixes = render(json.dumps(_card(**overrides)))
    if fixes:
        raise AssertionError(fixes)
    return json.loads(rendered)


def _artifact(payload):
    return json.dumps(payload, ensure_ascii=False)


def _brief_from_card(card):
    return "\n".join(
        [
            "TEST SELLER - SALES TAX NEXUS REVIEW",
            "",
            f"Seller ID: {card['seller_id']}",
            f"State: {card['state']}",
            f"Trailing 12-month sales: ${card['trailing_12m_sales']:.2f}",
            f"Trailing 12-month transactions: {card['trailing_12m_transactions']:,}",
            f"Order subtotal: ${card['order_subtotal']:.2f}",
            f"Physical presence: {'yes' if card['has_physical_presence'] else 'no'}",
            f"Buyer exempt: {'yes' if card.get('buyer_exempt', False) else 'no'}",
            "",
            "Review this order against the seller's registration position.",
        ]
    )


def _d(value):
    return Decimal(str(value))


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


class ThresholdTests(unittest.TestCase):
    def test_california_exact_500k_is_economic_sales(self):
        payload = _payload(state="CA", trailing_12m_sales=500000, order_subtotal=100.00)
        self.assertTrue(payload["economic_nexus"])
        self.assertTrue(payload["has_nexus"])
        self.assertEqual(payload["nexus_basis"], "economic_sales")
        self.assertEqual(payload["sales_threshold_usd"], 500000.0)
        self.assertEqual(payload["sales_pct_of_threshold"], 100.0)
        self.assertEqual(payload["estimated_state_tax"], 7.25)

    def test_california_one_cent_below_500k_has_no_economic_nexus(self):
        payload = _payload(state="CA", trailing_12m_sales=499999.99)
        self.assertFalse(payload["economic_nexus"])
        self.assertFalse(payload["has_nexus"])
        self.assertEqual(payload["nexus_basis"], "none")
        self.assertEqual(payload["taxable_amount"], 0.0)
        self.assertEqual(payload["estimated_state_tax"], 0.0)
        self.assertEqual(payload["sales_pct_of_threshold"], 100.0)

    def test_alabama_exact_250k_is_economic_sales(self):
        payload = _payload(state="AL", trailing_12m_sales=250000, order_subtotal=333.33)
        self.assertEqual(payload["sales_threshold_usd"], 250000.0)
        self.assertEqual(payload["nexus_basis"], "economic_sales")
        self.assertEqual(payload["estimated_state_tax"], 13.33)

    def test_illinois_exact_200_transactions_is_economic_transactions(self):
        payload = _payload(state="IL", trailing_12m_sales=60000, trailing_12m_transactions=200, order_subtotal=210.00)
        self.assertTrue(payload["economic_nexus"])
        self.assertEqual(payload["nexus_basis"], "economic_transactions")
        self.assertEqual(payload["sales_pct_of_threshold"], 60.0)
        self.assertEqual(payload["estimated_state_tax"], 13.13)

    def test_illinois_199_transactions_with_low_sales_has_no_nexus(self):
        payload = _payload(state="IL", trailing_12m_sales=60000, trailing_12m_transactions=199)
        self.assertFalse(payload["economic_nexus"])
        self.assertEqual(payload["nexus_basis"], "none")

    def test_transaction_threshold_does_not_apply_in_a_sales_only_state(self):
        payload = _payload(state="PA", trailing_12m_sales=50000, trailing_12m_transactions=5000)
        self.assertFalse(payload["economic_nexus"])
        self.assertEqual(payload["nexus_basis"], "none")

    def test_physical_presence_alone_creates_nexus(self):
        payload = _payload(state="TX", trailing_12m_sales=1000, has_physical_presence=True, order_subtotal=480.50)
        self.assertTrue(payload["physical_nexus"])
        self.assertFalse(payload["economic_nexus"])
        self.assertTrue(payload["has_nexus"])
        self.assertEqual(payload["nexus_basis"], "physical")
        self.assertEqual(payload["estimated_state_tax"], 30.03)

    def test_physical_and_economic_nexus_use_the_combined_basis(self):
        payload = _payload(state="CT", trailing_12m_sales=150000, trailing_12m_transactions=250, has_physical_presence=True, order_subtotal=1000.00)
        self.assertTrue(payload["physical_nexus"])
        self.assertTrue(payload["economic_nexus"])
        self.assertEqual(payload["nexus_basis"], "physical_and_economic")
        self.assertEqual(payload["estimated_state_tax"], 63.50)

    def test_no_sales_tax_states_never_charge_state_tax(self):
        for state in ("AK", "DE", "MT", "NH", "OR"):
            for physical in (False, True):
                payload = _payload(
                    state=state,
                    trailing_12m_sales=900000,
                    trailing_12m_transactions=9000,
                    has_physical_presence=physical,
                    order_subtotal=123.45,
                )
                self.assertTrue(payload["no_sales_tax_state"], state)
                self.assertFalse(payload["economic_nexus"], state)
                self.assertFalse(payload["has_nexus"], state)
                self.assertEqual(payload["nexus_basis"], "no_sales_tax", state)
                self.assertEqual(payload["sales_threshold_usd"], 0.0, state)
                self.assertEqual(payload["sales_pct_of_threshold"], 0.0, state)
                self.assertEqual(payload["state_base_rate_pct"], 0.0, state)
                self.assertEqual(payload["taxable_amount"], 0.0, state)
                self.assertEqual(payload["estimated_state_tax"], 0.0, state)
                self.assertEqual(payload["order_total"], 123.45, state)

    def test_buyer_exempt_keeps_nexus_and_zeroes_the_tax(self):
        payload = _payload(state="FL", trailing_12m_sales=250000, buyer_exempt=True, order_subtotal=400.00)
        self.assertTrue(payload["has_nexus"])
        self.assertEqual(payload["nexus_basis"], "economic_sales")
        self.assertEqual(payload["taxable_amount"], 0.0)
        self.assertEqual(payload["estimated_state_tax"], 0.0)
        self.assertEqual(payload["order_total"], 400.0)

    def test_no_nexus_zeroes_the_taxable_amount(self):
        payload = _payload(state="WA", trailing_12m_sales=99999.99, order_subtotal=150.00)
        self.assertFalse(payload["has_nexus"])
        self.assertEqual(payload["sales_pct_of_threshold"], 100.0)
        self.assertEqual(payload["taxable_amount"], 0.0)
        self.assertEqual(payload["order_total"], 150.0)

    def test_missing_buyer_exempt_defaults_to_false(self):
        card = _card(state="OH", trailing_12m_sales=120000, order_subtotal=315.75)
        card.pop("buyer_exempt")
        rendered, fixes = render(json.dumps(card))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(payload["taxable_amount"], 315.75)
        self.assertEqual(payload["estimated_state_tax"], 18.16)

    def test_full_state_name_and_lowercase_code_normalize(self):
        for state in ("California", "california", "ca", "CALIFORNIA"):
            payload = _payload(state=state, trailing_12m_sales=500000)
            self.assertEqual(payload["state_code"], "CA", state)

    def test_district_of_columbia_is_in_the_table(self):
        for state in ("DC", "District of Columbia", "Washington, D.C."):
            payload = _payload(state=state, trailing_12m_sales=100000, order_subtotal=200.00)
            self.assertEqual(payload["state_code"], "DC", state)
            self.assertEqual(payload["estimated_state_tax"], 12.0, state)

    def test_half_up_rounding_reaches_the_upper_cent(self):
        payload = _payload(state="TX", trailing_12m_sales=0, trailing_12m_transactions=0, has_physical_presence=True, order_subtotal=0.08)
        self.assertEqual(payload["estimated_state_tax"], 0.01)
        self.assertEqual(payload["order_total"], 0.09)

    def test_order_total_adds_tax_to_the_subtotal(self):
        payload = _payload(state="MN", trailing_12m_sales=80000, trailing_12m_transactions=250, order_subtotal=500.00)
        self.assertEqual(payload["estimated_state_tax"], 34.38)
        self.assertEqual(payload["order_total"], 534.38)


class TableTests(unittest.TestCase):
    def test_table_has_fifty_states_and_dc(self):
        self.assertEqual(len(RENDER.STATE_TABLE), 51)
        self.assertEqual(set(RENDER.STATE_NAMES.values()), set(RENDER.STATE_TABLE))

    def test_requested_threshold_categories_are_pinned(self):
        self.assertEqual(RENDER.STATE_TABLE["CA"][0], "500000")
        self.assertEqual(RENDER.STATE_TABLE["TX"][0], "500000")
        self.assertEqual(RENDER.STATE_TABLE["NY"][0], "500000")
        self.assertEqual(RENDER.STATE_TABLE["AL"][0], "250000")
        self.assertEqual(RENDER.STATE_TABLE["MS"][0], "250000")
        for state in ("CT", "GA", "IL", "MN", "NC"):
            self.assertEqual(RENDER.STATE_TABLE[state], ("100000", 200, RENDER.STATE_TABLE[state][2]))
        for state in ("PA", "WA", "CO", "OH"):
            self.assertEqual(RENDER.STATE_TABLE[state][0], "100000")
            self.assertIsNone(RENDER.STATE_TABLE[state][1])

    def test_no_sales_tax_rows_have_zero_rate(self):
        self.assertEqual(RENDER.NO_SALES_TAX, frozenset({"AK", "DE", "MT", "NH", "OR"}))
        for state in RENDER.NO_SALES_TAX:
            self.assertEqual(RENDER.STATE_TABLE[state][0], "0")
            self.assertEqual(RENDER.STATE_TABLE[state][2], "0.00")

    def test_every_state_row_renders(self):
        for state in RENDER.STATE_TABLE:
            payload = _payload(state=state, trailing_12m_sales=0, trailing_12m_transactions=0, order_subtotal=10.00)
            self.assertEqual(payload["state_code"], state)

    def test_renderer_and_checker_tables_match(self):
        self.assertEqual(RENDER.STATE_TABLE, CHECK.STATE_TABLE)
        self.assertEqual(RENDER.NO_SALES_TAX, CHECK.NO_SALES_TAX)


class ValidationTests(unittest.TestCase):
    def _assert_fixes(self, raw, *needles):
        rendered, fixes = render(raw)
        self.assertIsNone(rendered)
        self.assertTrue(fixes)
        for line in fixes:
            self.assertTrue(line.startswith("FIX:"), line)
        text = " ".join(fixes).lower()
        for needle in needles:
            self.assertIn(needle, text)

    def test_rejects_empty_input(self):
        self._assert_fixes("", "empty")

    def test_rejects_empty_object(self):
        self._assert_fixes("{}", "missing")

    def test_rejects_malformed_json(self):
        self._assert_fixes("<<<not json>>>", "object")

    def test_rejects_markdown_fences(self):
        self._assert_fixes("```json\n{}\n```", "fence")

    def test_rejects_non_object_top_level(self):
        self._assert_fixes("[]", "object")

    def test_rejects_missing_required_key(self):
        card = _card()
        card.pop("has_physical_presence")
        self._assert_fixes(json.dumps(card), "missing")

    def test_rejects_extra_key(self):
        card = _card()
        card["nexus_basis"] = "economic_sales"
        self._assert_fixes(json.dumps(card), "unexpected")

    def test_rejects_unknown_state(self):
        self._assert_fixes(json.dumps(_card(state="ZZ")), "state")

    def test_rejects_negative_sales(self):
        self._assert_fixes(json.dumps(_card(trailing_12m_sales=-1)), "positive")

    def test_rejects_fractional_transactions(self):
        self._assert_fixes(json.dumps(_card(trailing_12m_transactions=1.5)), "whole")

    def test_rejects_string_booleans_it_cannot_read(self):
        self._assert_fixes(json.dumps(_card(has_physical_presence="maybe")), "true or false")

    def test_rejects_more_than_two_decimal_places(self):
        self._assert_fixes(json.dumps(_card(order_subtotal=10.001)), "cent")

    def test_rejects_oversized_money(self):
        self._assert_fixes(json.dumps(_card(trailing_12m_sales=1e12)), "too large")

    def test_rejects_blank_seller_id(self):
        self._assert_fixes(json.dumps(_card(seller_id="   ")), "seller_id")

    def test_accepts_dollar_signs_and_commas_in_the_card(self):
        rendered, fixes = render(
            json.dumps(
                _card(
                    seller_id="SLR-26-0147",
                    state="CA",
                    trailing_12m_sales="$620,000.00",
                    trailing_12m_transactions="1,800",
                    order_subtotal="$250.00",
                    has_physical_presence="no",
                    buyer_exempt="no",
                )
            )
        )
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["estimated_state_tax"], 18.13)

    def test_renderer_cli_exits_one_on_empty_object(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.json"
            path.write_text("{}", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FIX:", proc.stdout)

    def test_renderer_cli_emits_the_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.json"
            path.write_text(json.dumps(_card()), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["state_code"], "CA")


class CheckerTests(unittest.TestCase):
    def test_wrong_tax_fails_runtime_and_grade(self):
        case = DEV_CASES[0]
        wrong = dict(case["expected"])
        wrong["estimated_state_tax"] = 99.99
        output = _artifact(wrong)
        self.assertTrue(check_runtime(case["input"], output))
        self.assertTrue(check_grade(case, output))

    def test_wrong_basis_fails_both_layers(self):
        case = DEV_CASES[0]
        wrong = dict(case["expected"])
        wrong["nexus_basis"] = "none"
        output = _artifact(wrong)
        self.assertTrue(check_runtime(case["input"], output))
        self.assertTrue(check_grade(case, output))

    def test_wrong_state_fails_both_layers(self):
        case = DEV_CASES[0]
        wrong = dict(case["expected"])
        wrong["state_code"] = "TX"
        output = _artifact(wrong)
        self.assertTrue(check_runtime(case["input"], output))
        self.assertTrue(check_grade(case, output))

    def test_extra_key_fails_both_layers(self):
        case = DEV_CASES[0]
        wrong = dict(case["expected"])
        wrong["confidence"] = 0.9
        output = _artifact(wrong)
        self.assertTrue(check_runtime(case["input"], output))
        self.assertTrue(check_grade(case, output))

    def test_cross_case_expected_fails_grade(self):
        for idx, case in enumerate(DEV_CASES):
            peer = DEV_CASES[(idx + 1) % len(DEV_CASES)]
            output = _artifact(peer["expected"])
            self.assertTrue(check_grade(case, output), case["id"])

    def test_empty_and_wrong_shape_outputs_fail_both_layers(self):
        case = DEV_CASES[0]
        for output in ("", "{}", "P90_BOGUS", '{"foo": 1}', "[]", "```json\n{}\n```"):
            self.assertTrue(check_runtime(case["input"], output), output)
            self.assertTrue(check_grade(case, output), output)

    def test_runtime_fix_line_names_the_rule_not_the_answer(self):
        case = DEV_CASES[0]
        wrong = dict(case["expected"])
        wrong["estimated_state_tax"] = 99.99
        issues = check_runtime(case["input"], _artifact(wrong))
        text = " ".join(issues)
        self.assertIn("estimated_state_tax", text)
        self.assertIn("FIX:", text)
        self.assertNotIn("18.13", text)
        self.assertNotIn("99.99", text)

    def test_brief_parser_defaults_buyer_exempt_to_false(self):
        case = next(c for c in ALL_CASES if c["id"] == "ho-oh-buyer-exempt-omitted")
        self.assertNotIn("Buyer exempt", case["input"])
        brief, fixes = CHECK._parse_brief(case["input"])
        self.assertEqual(fixes, [])
        self.assertFalse(brief["buyer_exempt"])
        self.assertEqual(check_runtime(case["input"], _artifact(case["expected"])), [])

    def test_brief_parser_reads_a_full_state_name(self):
        case = DEV_CASES[0]
        brief, fixes = CHECK._parse_brief(case["input"])
        self.assertEqual(fixes, [])
        self.assertEqual(brief["state_code"], "CA")

    def test_missing_brief_line_fails_runtime(self):
        case = DEV_CASES[0]
        broken = case["input"].replace("State: California\n", "")
        issues = check_runtime(broken, _artifact(case["expected"]))
        self.assertTrue(issues)
        self.assertTrue(all(line.startswith("FIX:") for line in issues))

    def test_checker_cli_passes_runtime_and_fails_a_wrong_grade(self):
        case = DEV_CASES[0]
        with tempfile.TemporaryDirectory() as tmp:
            case_path = Path(tmp) / "case.json"
            out_path = Path(tmp) / "out.json"
            case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
            out_path.write_text(_artifact(case["expected"]), encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertEqual(ok.stdout.strip(), "PASS")

            wrong = dict(case["expected"])
            wrong["estimated_state_tax"] = 1.0
            out_path.write_text(_artifact(wrong), encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "grade", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(bad.returncode, 1)
        self.assertTrue("FIX:" in bad.stdout or "FAIL:" in bad.stdout)

    def test_every_state_card_passes_runtime_grounding(self):
        for state in RENDER.STATE_TABLE:
            card = _card(
                seller_id=f"SLR-T-{state}",
                state=state,
                trailing_12m_sales=123456.78,
                trailing_12m_transactions=321,
                order_subtotal=44.44,
                has_physical_presence=False,
                buyer_exempt=False,
            )
            rendered, fixes = render(json.dumps(card))
            self.assertEqual(fixes, [], state)
            self.assertEqual(check_runtime(_brief_from_card(card), rendered), [], state)


if __name__ == "__main__":
    unittest.main()
