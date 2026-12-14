"""Unit tests for the us-state-tax-router renderer and checker.

Proves every dev and held-out brief round-trips through the renderer to its expected card,
that all 51 jurisdictions are pinned, that flat, progressive, no-income-tax, local-rate,
rounding, boundary, and multi-state rules hold, and that realistic broken, wrong, or
cross-case artifacts fail the runtime and grade layers with rule-only diagnostics.
"""

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "us-state-tax-router"
SCRIPTS = SKILL_DIR / "scripts"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("us_state_tax_router_render", SCRIPTS / "render.py")
CHECK = _load("us_state_tax_router_check", SCRIPTS / "check.py")

render = RENDER.render
compute_render = RENDER.compute
compute_check = CHECK.compute
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
parse_brief = CHECK.parse_brief


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES
CARD_KEYS = ("taxpayer_id", "state", "filing_status", "taxable_income", "local_rate_pct", "multi_state")
OUTPUT_KEYS = CHECK.OUTPUT_KEYS


def _d(value):
    return Decimal(str(value))


def _base_card(**overrides):
    card = {
        "taxpayer_id": "TP-TEST-0001",
        "state": "California",
        "filing_status": "single",
        "taxable_income": 100000,
        "local_rate_pct": 0,
        "multi_state": False,
    }
    card.update(overrides)
    return card


def _computed(**overrides):
    clean = {key: (str(value) if isinstance(value, Decimal) else value) for key, value in overrides.items()}
    return RENDER.compute(RENDER.validate_card(_base_card(**clean)))


def _card_from_case(case):
    facts = parse_brief(case["input"])
    return json.dumps(
        {
            "taxpayer_id": facts["taxpayer_id"],
            "state": facts["state_code"],
            "filing_status": facts["filing_status"],
            "taxable_income": float(facts["taxable_income"]),
            "local_rate_pct": float(facts["local_rate_pct"]),
            "multi_state": facts["multi_state"],
        }
    )


def _messages_have_no_answer_values(messages, case):
    joined = "\n".join(messages)
    if any(ch.isdigit() for ch in joined):
        return False
    return case["expected"]["taxpayer_id"] not in joined


class TestTableCoverage(unittest.TestCase):
    def test_all_51_jurisdictions_are_pinned_and_normalized(self):
        self.assertEqual(len(RENDER.STATE_NAMES), 51)
        self.assertEqual(len(set(RENDER.STATE_NAMES.values())), 51)
        for code, name in RENDER.STATE_NAMES.items():
            with self.subTest(code=code):
                self.assertRegex(code, r"^[A-Z]{2}$")
                self.assertTrue(name)
                self.assertEqual(RENDER.normalize_state(code), code)
                self.assertEqual(RENDER.normalize_state(code.lower()), code)
                self.assertEqual(RENDER.normalize_state(name), code)
                self.assertEqual(RENDER.normalize_state(name.lower()), code)
                regime, table = RENDER.regime_for(code)
                self.assertIn(regime, RENDER.REGIMES)
                if regime == "no_income_tax":
                    self.assertIsNone(table)
                elif regime == "flat":
                    self.assertIsInstance(table, Decimal)
                    self.assertGreater(table, Decimal("0"))
                else:
                    self.assertIn("single", table)
                    self.assertIn("mfj", table)

    def test_regime_sets_are_exact(self):
        self.assertEqual(
            RENDER.NO_INCOME_TAX,
            frozenset({"AK", "FL", "NV", "NH", "SD", "TN", "TX", "WA", "WY"}),
        )
        self.assertEqual(
            RENDER.FLAT_RATES,
            {
                "AZ": Decimal("0.025"),
                "CO": Decimal("0.044"),
                "GA": Decimal("0.0539"),
                "ID": Decimal("0.05695"),
                "IL": Decimal("0.0495"),
                "IN": Decimal("0.03"),
                "IA": Decimal("0.038"),
                "KY": Decimal("0.04"),
                "LA": Decimal("0.03"),
                "MI": Decimal("0.0425"),
                "MS": Decimal("0.044"),
                "NC": Decimal("0.0425"),
                "PA": Decimal("0.0307"),
                "UT": Decimal("0.0455"),
            },
        )
        self.assertEqual(
            set(RENDER.PROGRESSIVE_BRACKETS),
            {"CA", "NY", "NJ", "MA", "MD", "MN", "OH", "OR", "VA", "WI", "CT", "DC", "ME", "MO", "SC", "VT", "HI"},
        )
        covered = set(RENDER.NO_INCOME_TAX) | set(RENDER.FLAT_RATES) | set(RENDER.PROGRESSIVE_BRACKETS)
        self.assertEqual(
            set(RENDER.STATE_NAMES) - covered,
            {"AL", "AR", "DE", "KS", "MT", "NE", "NM", "ND", "OK", "RI", "WV"},
        )

    def test_every_bracket_schedule_is_well_formed(self):
        schedules = []
        for table in RENDER.PROGRESSIVE_BRACKETS.values():
            schedules.extend(table.values())
        schedules.extend(RENDER.FALLBACK_BRACKETS.values())
        for brackets in schedules:
            with self.subTest(brackets=brackets[:2]):
                self.assertTrue(brackets)
                previous = None
                for index, (upper, rate) in enumerate(brackets):
                    self.assertGreaterEqual(rate, Decimal("0"))
                    self.assertLess(rate, Decimal("0.2"))
                    if upper is None:
                        self.assertEqual(index, len(brackets) - 1)
                    else:
                        if previous is not None:
                            self.assertGreater(upper, previous)
                        previous = upper
                self.assertIsNone(brackets[-1][0])

    def test_renderer_and_checker_tables_match(self):
        self.assertEqual(RENDER.STATE_NAMES, CHECK.STATE_NAMES)
        self.assertEqual(RENDER.NO_INCOME_TAX, CHECK.NO_INCOME_TAX)
        self.assertEqual(RENDER.FLAT_RATES, CHECK.FLAT_RATES)
        self.assertEqual(RENDER.PROGRESSIVE_BRACKETS, CHECK.PROGRESSIVE_BRACKETS)
        self.assertEqual(RENDER.FALLBACK_BRACKETS, CHECK.FALLBACK_BRACKETS)


class TestNormalization(unittest.TestCase):
    def test_state_names_codes_and_aliases(self):
        cases = {
            "California": "CA",
            "california": "CA",
            "CA": "CA",
            "ca": "CA",
            "New York": "NY",
            "N.Y.": "NY",
            "District of Columbia": "DC",
            "D.C.": "DC",
            "Washington, D.C.": "DC",
            "Washington": "WA",
            "Pennsylvania": "PA",
            "Pa.": "PA",
            "  Ohio  ": "OH",
        }
        for raw, code in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(RENDER.normalize_state(raw), code)

    def test_invalid_states_are_rejected(self):
        for raw in ("", "   ", "XX", "Canada", "New York City", None, 123, True):
            with self.subTest(raw=raw):
                self.assertIsNone(RENDER.normalize_state(raw))

    def test_filing_status_tokens(self):
        for raw, token in (("single", "single"), ("Single", "single"), ("MFJ", "mfj"), ("mfj", "mfj")):
            with self.subTest(raw=raw):
                self.assertEqual(RENDER.normalize_status(raw), token)
        for raw in ("married filing jointly", "hoh", "head of household", "", None, 1, True):
            with self.subTest(raw=raw):
                self.assertIsNone(RENDER.normalize_status(raw))


class TestRendererMath(unittest.TestCase):
    def test_no_income_tax_states_return_zero_state_tax(self):
        for code in RENDER.NO_INCOME_TAX:
            for status in ("single", "mfj"):
                with self.subTest(code=code, status=status):
                    out = _computed(state=code, filing_status=status, taxable_income=123456.78, local_rate_pct=1.25)
                    self.assertEqual(out["regime"], "no_income_tax")
                    self.assertEqual(out["state_tax"], Decimal("0.00"))
                    self.assertEqual(out["effective_state_rate_pct"], Decimal("0.00"))
                    self.assertEqual(out["marginal_state_rate_pct"], Decimal("0.00"))
                    self.assertEqual(out["local_tax"], Decimal("1543.21"))
                    self.assertEqual(out["total_state_local_tax"], Decimal("1543.21"))

    def test_flat_rates_are_pinned(self):
        for code, rate in RENDER.FLAT_RATES.items():
            with self.subTest(code=code):
                out = _computed(state=code, taxable_income=100000, local_rate_pct=0)
                self.assertEqual(out["regime"], "flat")
                self.assertEqual(out["state_tax"], RENDER._q2(Decimal("100000") * rate))
                self.assertEqual(out["marginal_state_rate_pct"], RENDER._q2(rate * Decimal("100")))
                self.assertEqual(out["effective_state_rate_pct"], out["marginal_state_rate_pct"])

    def test_flat_three_decimal_rate_is_rounded_half_up(self):
        out = _computed(state="ID", taxable_income=100000)
        self.assertEqual(out["state_tax"], Decimal("5695.00"))
        self.assertEqual(out["marginal_state_rate_pct"], Decimal("5.70"))
        self.assertEqual(out["effective_state_rate_pct"], Decimal("5.70"))

    def test_progressive_reference_points(self):
        cases = [
            ("CA", "mfj", 180000, "9824.72", "5.46", "9.30"),
            ("NY", "single", 120000, "6631.75", "5.53", "6.00"),
            ("NJ", "mfj", 155000, "5831.00", "3.76", "6.37"),
            ("MN", "mfj", 210000, "13880.80", "6.61", "7.85"),
            ("CT", "mfj", 260000, "13100.00", "5.04", "6.00"),
            ("MD", "mfj", 168000, "7972.50", "4.75", "5.00"),
            ("ME", "single", 58000, "3660.40", "6.31", "6.75"),
            ("OH", "single", 66000, "2114.63", "3.20", "3.50"),
            ("OR", "mfj", 195000, "16460.50", "8.44", "8.75"),
            ("VA", "single", 83000, "4515.00", "5.44", "5.75"),
            ("WI", "mfj", 172000, "8600.48", "5.00", "5.30"),
            ("DC", "single", 74000, "4690.00", "6.34", "8.50"),
            ("MO", "mfj", 36000, "1652.15", "4.59", "4.95"),
            ("SC", "single", 64000, "3290.64", "5.14", "6.20"),
            ("VT", "mfj", 156000, "7832.50", "5.02", "6.60"),
            ("HI", "single", 95000, "7485.60", "7.88", "9.00"),
        ]
        for code, status, income, tax, effective, marginal in cases:
            with self.subTest(code=code, status=status, income=income):
                out = _computed(state=code, filing_status=status, taxable_income=income)
                self.assertEqual(out["regime"], "progressive")
                self.assertEqual(out["state_tax"], _d(tax))
                self.assertEqual(out["effective_state_rate_pct"], _d(effective))
                self.assertEqual(out["marginal_state_rate_pct"], _d(marginal))

    def test_bracket_boundary_uses_lower_bracket_at_upper(self):
        at_boundary = _computed(state="CA", taxable_income=10756)
        above = _computed(state="CA", taxable_income=10757)
        self.assertEqual(at_boundary["state_tax"], Decimal("107.56"))
        self.assertEqual(at_boundary["marginal_state_rate_pct"], Decimal("1.00"))
        self.assertEqual(above["state_tax"], Decimal("107.58"))
        self.assertEqual(above["marginal_state_rate_pct"], Decimal("2.00"))

    def test_zero_taxable_income(self):
        cases = [
            ("CA", Decimal("1.00")),
            ("SC", Decimal("0.00")),
            ("ID", Decimal("5.70")),
            ("TX", Decimal("0.00")),
        ]
        for code, marginal in cases:
            with self.subTest(code=code):
                out = _computed(state=code, taxable_income=0, local_rate_pct=0)
                self.assertEqual(out["state_tax"], Decimal("0.00"))
                self.assertEqual(out["local_tax"], Decimal("0.00"))
                self.assertEqual(out["total_state_local_tax"], Decimal("0.00"))
                self.assertEqual(out["effective_state_rate_pct"], Decimal("0.00"))
                self.assertEqual(out["marginal_state_rate_pct"], marginal)

    def test_local_tax_rounds_half_up(self):
        cases = [
            ("TX", "10.10", "5.0", "0.51"),
            ("TX", 1, 0.5, "0.01"),
            ("PA", 82555, "1.0", "825.55"),
        ]
        for code, income, rate, expected in cases:
            with self.subTest(code=code, income=income, rate=rate):
                out = _computed(state=code, taxable_income=income, local_rate_pct=rate)
                self.assertEqual(out["local_tax"], _d(expected))

    def test_total_is_state_plus_local(self):
        out = _computed(state="OH", taxable_income=66000, local_rate_pct=2.5)
        self.assertEqual(out["state_tax"], Decimal("2114.63"))
        self.assertEqual(out["local_tax"], Decimal("1650.00"))
        self.assertEqual(out["total_state_local_tax"], Decimal("3764.63"))

    def test_effective_rate_is_capped_after_cent_rounding(self):
        out = _computed(state="ID", taxable_income=1)
        self.assertEqual(out["state_tax"], Decimal("0.06"))
        self.assertEqual(out["marginal_state_rate_pct"], Decimal("5.70"))
        self.assertEqual(out["effective_state_rate_pct"], Decimal("5.70"))
        self.assertLessEqual(out["effective_state_rate_pct"], out["marginal_state_rate_pct"])

    def test_invariants_hold_across_all_jurisdictions_and_incomes(self):
        incomes = (0, 1, 2, 3, 7, 99, 250, 1000, Decimal("12345.67"), 1000000, 50000000)
        for code in RENDER.STATE_NAMES:
            for status in ("single", "mfj"):
                for income in incomes:
                    with self.subTest(code=code, status=status, income=income):
                        out = _computed(state=code, filing_status=status, taxable_income=income, local_rate_pct=1)
                        self.assertIn(out["regime"], RENDER.REGIMES)
                        self.assertGreaterEqual(out["state_tax"], Decimal("0.00"))
                        self.assertGreaterEqual(out["local_tax"], Decimal("0.00"))
                        self.assertEqual(
                            out["total_state_local_tax"],
                            RENDER._q2(out["state_tax"] + out["local_tax"]),
                        )
                        self.assertLessEqual(
                            out["effective_state_rate_pct"],
                            out["marginal_state_rate_pct"],
                        )

    def test_multistate_flag_maps_directly_to_escalation(self):
        self.assertTrue(_computed(multi_state=True)["needs_multistate_escalation"])
        self.assertFalse(_computed(multi_state=False)["needs_multistate_escalation"])

    def test_render_returns_float_money_and_boolean_flag(self):
        out = json.loads(render(json.dumps(_base_card(state="PA", taxable_income=82000, local_rate_pct=1.0))))
        self.assertIsInstance(out["state_tax"], float)
        self.assertIsInstance(out["local_tax"], float)
        self.assertIsInstance(out["effective_state_rate_pct"], float)
        self.assertIsInstance(out["needs_multistate_escalation"], bool)
        self.assertEqual(out["total_state_local_tax"], 3337.4)


class TestRendererValidation(unittest.TestCase):
    def test_accepts_numeric_strings_and_name_variants(self):
        card = _base_card(
            state="Pennsylvania",
            filing_status="Single",
            taxable_income="82,000.00",
            local_rate_pct="1.0",
        )
        out = json.loads(render(json.dumps(card)))
        self.assertEqual(out["state_code"], "PA")
        self.assertEqual(out["state_tax"], 2517.4)
        self.assertEqual(out["local_tax"], 820.0)

    def test_rejects_malformed_and_out_of_scope_cards(self):
        base = _base_card()
        missing = dict(base)
        missing.pop("state")
        extra = dict(base)
        extra["county"] = "Allegheny"
        bad_cards = [
            "",
            " ",
            "{}",
            "not json",
            "[]",
            "```json\n" + json.dumps(base) + "\n```",
            json.dumps(missing),
            json.dumps(extra),
            json.dumps(_base_card(state="XX")),
            json.dumps(_base_card(state="Canada")),
            json.dumps(_base_card(state=123)),
            json.dumps(_base_card(filing_status="hoh")),
            json.dumps(_base_card(filing_status=1)),
            json.dumps(_base_card(taxable_income=-1)),
            json.dumps(_base_card(taxable_income=True)),
            json.dumps(_base_card(taxable_income="not money")),
            json.dumps(_base_card(taxable_income=[1])),
            json.dumps(_base_card(local_rate_pct=-1)),
            json.dumps(_base_card(local_rate_pct=21)),
            json.dumps(_base_card(local_rate_pct=True)),
            json.dumps(_base_card(local_rate_pct="not a rate")),
            json.dumps(_base_card(multi_state="true")),
            json.dumps(_base_card(multi_state=1)),
            json.dumps(_base_card(taxpayer_id="")),
            json.dumps(_base_card(taxpayer_id="A\nB")),
            json.dumps(_base_card(taxpayer_id="X" * 41)),
        ]
        for raw in bad_cards:
            with self.subTest(raw=raw[:50]):
                with self.assertRaises(RENDER.CardError) as caught:
                    render(raw)
                self.assertTrue(caught.exception.fixes)
                self.assertTrue(all(line.startswith("FIX: ") for line in caught.exception.fixes))

    def test_empty_object_names_every_missing_key(self):
        with self.assertRaises(RENDER.CardError) as caught:
            render("{}")
        fixes = caught.exception.fixes
        self.assertEqual(len(fixes), 6)
        for key in CARD_KEYS:
            self.assertTrue(any(f"`{key}`" in line for line in fixes), key)

    def test_parse_card_accepts_surrounding_whitespace(self):
        raw = "\n  " + json.dumps(_base_card(state="TX")) + "  \n"
        out = json.loads(render(raw))
        self.assertEqual(out["state_code"], "TX")


class TestChecker(unittest.TestCase):
    def test_every_case_round_trips(self):
        self.assertEqual(len(ALL_CASES), 28)
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                output = render(_card_from_case(case))
                self.assertEqual(json.loads(output), case["expected"])
                self.assertEqual(check_runtime(case["input"], output), [])
                self.assertEqual(check_grade(case, output), [])

    def test_expected_values_are_grounded_in_the_brief(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                facts = parse_brief(case["input"])
                recomputed = compute_check(facts)
                for key in OUTPUT_KEYS:
                    want = recomputed[key]
                    got = case["expected"][key]
                    if isinstance(want, Decimal):
                        self.assertEqual(CHECK._dec_number(got), CHECK._dec_number(want), key)
                    else:
                        self.assertEqual(got, want, key)

    def test_runtime_rejects_wrong_scalar_fields(self):
        case = DEV_CASES[5]
        output = render(_card_from_case(case))
        data = json.loads(output)
        mutations = {
            "taxpayer_id": data["taxpayer_id"] + "X",
            "state_code": "CA" if data["state_code"] != "CA" else "TX",
            "regime": "flat" if data["regime"] != "flat" else "progressive",
            "state_tax": data["state_tax"] + 0.01,
            "local_tax": data["local_tax"] + 0.01,
            "total_state_local_tax": data["total_state_local_tax"] + 0.01,
            "effective_state_rate_pct": data["effective_state_rate_pct"] + 0.01,
            "marginal_state_rate_pct": data["marginal_state_rate_pct"] + 0.01,
        }
        for key, value in mutations.items():
            with self.subTest(key=key):
                mutated = json.loads(output)
                mutated[key] = value
                messages = check_runtime(case["input"], json.dumps(mutated))
                self.assertTrue(messages)
                self.assertTrue(all(line.startswith("FIX: ") for line in messages))
                self.assertIn(key, "\n".join(messages))
                self.assertTrue(_messages_have_no_answer_values(messages, case))
        flipped = json.loads(output)
        flipped["needs_multistate_escalation"] = not flipped["needs_multistate_escalation"]
        messages = check_runtime(case["input"], json.dumps(flipped))
        self.assertIn("needs_multistate_escalation", "\n".join(messages))

    def test_runtime_structure_errors(self):
        case = DEV_CASES[5]
        valid = json.loads(render(_card_from_case(case)))
        missing = dict(valid)
        missing.pop("state_tax")
        negative = json.loads(json.dumps(valid))
        negative["state_tax"] = -1
        high_effective = json.loads(json.dumps(valid))
        high_effective["effective_state_rate_pct"] = high_effective["marginal_state_rate_pct"] + 1
        wrong_total = json.loads(json.dumps(valid))
        wrong_total["total_state_local_tax"] = wrong_total["total_state_local_tax"] + 1
        bad_flag = json.loads(json.dumps(valid))
        bad_flag["needs_multistate_escalation"] = "false"
        outputs = [
            "",
            "{}",
            json.dumps({"x": "y"}),
            json.dumps(missing),
            json.dumps({**valid, "state_code": "ca"}),
            json.dumps({**valid, "regime": "mixed"}),
            json.dumps(negative),
            json.dumps(high_effective),
            json.dumps(wrong_total),
            json.dumps(bad_flag),
        ]
        for output in outputs:
            with self.subTest(output=output[:50]):
                messages = check_runtime(case["input"], output)
                self.assertTrue(messages)
                self.assertTrue(all(line.startswith("FIX: ") for line in messages))
                self.assertFalse(any(ch.isdigit() for ch in "\n".join(messages)))

    def test_runtime_rejects_another_cases_output(self):
        first, second = DEV_CASES[0], DEV_CASES[1]
        messages = check_runtime(first["input"], render(_card_from_case(second)))
        self.assertTrue(messages)
        self.assertTrue(all(line.startswith("FIX: ") for line in messages))
        self.assertTrue(_messages_have_no_answer_values(messages, first))

    def test_runtime_rejects_fixed_bad_outputs_identically(self):
        outputs = ["", "{}", "P90_BOGUS_PROBE", json.dumps({"x": "y"})]
        for output in outputs:
            with self.subTest(output=output):
                first = DEV_CASES[0]
                second = HELDOUT_CASES[0]
                messages = check_runtime(first["input"], output)
                self.assertTrue(messages)
                self.assertTrue(all(line.startswith("FIX: ") for line in messages))
                self.assertFalse(any(ch.isdigit() for ch in "\n".join(messages)))
                self.assertEqual(messages, check_runtime(second["input"], output))

    def test_grade_rejects_mutated_expected(self):
        case = DEV_CASES[0]
        output = render(_card_from_case(case))
        mutated = json.loads(json.dumps(case))
        mutated["expected"]["state_tax"] = mutated["expected"]["state_tax"] + 1
        messages = check_grade(mutated, output)
        self.assertTrue(any(line.startswith("FAIL: ") for line in messages))

    def test_grade_rejects_another_cases_output(self):
        messages = check_grade(DEV_CASES[0], render(_card_from_case(DEV_CASES[1])))
        self.assertTrue(messages)
        self.assertTrue(all(line.startswith("FIX: ") for line in messages))

    def test_brief_errors_are_explicit(self):
        valid = DEV_CASES[0]["input"]
        cases = [
            valid.replace("State: Texas\n", ""),
            valid.replace("State: Texas", "State: Canada"),
            valid.replace("Filing status: single", "Filing status: hoh"),
            valid.replace("Taxable income: 75,000.00", "Taxable income: -1.00"),
            valid.replace("Taxable income: 75,000.00", "Taxable income: not money"),
            valid.replace("Local rate pct: 0.00", "Local rate pct: 25.0"),
            valid.replace("Multi-state: false", "Multi-state: yes"),
            valid.replace("State: Texas", "State: Texas\nState: Texas"),
            valid.replace("Taxpayer ID: ST-26-1001", "Taxpayer ID: "),
            valid.replace("Taxpayer ID: ST-26-1001", "Taxpayer ID: " + "X" * 41),
        ]
        for text in cases:
            with self.subTest(text=text[:60]):
                with self.assertRaises(CHECK.BriefError) as caught:
                    parse_brief(text)
                self.assertTrue(str(caught.exception).startswith("FIX: "))

    def test_brief_defaults_missing_optional_lines(self):
        text = (
            "2026 STATE INCOME TAX INTAKE - TAXPAYER BRIEF\n"
            "Taxpayer ID: ST-26-9001\n"
            "State: IL\n"
            "Filing status: mfj\n"
            "Taxable income: 96,000.00\n"
        )
        facts = parse_brief(text)
        self.assertEqual(facts["local_rate_pct"], Decimal("0.00"))
        self.assertFalse(facts["multi_state"])

    def test_brief_accepts_names_and_codes(self):
        for raw in ("Pennsylvania", "PA", "pa", "Pa."):
            with self.subTest(raw=raw):
                text = (
                    "Taxpayer ID: ST-26-9002\n"
                    f"State: {raw}\n"
                    "Filing status: single\n"
                    "Taxable income: 82000\n"
                )
                self.assertEqual(parse_brief(text)["state_code"], "PA")

    def test_renderer_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "card.json"
            good.write_text(json.dumps(_base_card(state="PA", taxable_income=82000, local_rate_pct=1.0)), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(good)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["state_code"], "PA")
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(bad)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertTrue(proc.stdout.startswith("FIX: "))

    def test_checker_cli(self):
        case = DEV_CASES[0]
        output = render(_card_from_case(case))
        with tempfile.TemporaryDirectory() as tmp:
            case_path = Path(tmp) / "case.json"
            out_path = Path(tmp) / "output.txt"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(output, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.strip(), "PASS")
            out_path.write_text("{}", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertTrue(proc.stdout.startswith("FIX: "))


class TestEvalData(unittest.TestCase):
    def test_split_sizes_and_distinct_ids_and_inputs(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 18)
        ids = [case["id"] for case in ALL_CASES]
        self.assertEqual(len(ids), len(set(ids)))
        inputs = [case["input"] for case in ALL_CASES]
        self.assertEqual(len(inputs), len(set(inputs)))
        self.assertFalse(set(case["id"] for case in DEV_CASES) & set(case["id"] for case in HELDOUT_CASES))
        self.assertFalse(set(inputs[:10]) & set(inputs[10:]))

    def test_state_and_regime_coverage(self):
        dev_states = {case["expected"]["state_code"] for case in DEV_CASES}
        heldout_states = {case["expected"]["state_code"] for case in HELDOUT_CASES}
        self.assertEqual(
            dev_states,
            {"TX", "FL", "PA", "IL", "CA", "NY", "NJ", "MA", "GA", "MN"},
        )
        self.assertEqual(
            heldout_states,
            {"AK", "AZ", "CO", "CT", "DC", "MD", "ME", "OH", "OR", "VA", "WI", "NC", "UT", "IA", "MO", "SC", "VT", "HI"},
        )
        self.assertFalse(dev_states & heldout_states)
        regimes = {case["expected"]["regime"] for case in ALL_CASES}
        self.assertEqual(regimes, {"no_income_tax", "flat", "progressive"})
        self.assertTrue(any(case["expected"]["needs_multistate_escalation"] for case in DEV_CASES))
        self.assertTrue(any(case["expected"]["needs_multistate_escalation"] for case in HELDOUT_CASES))
        self.assertTrue(any(case["expected"]["local_tax"] > 0 for case in DEV_CASES))
        self.assertTrue(any(case["expected"]["local_tax"] > 0 for case in HELDOUT_CASES))
        statuses = {parse_brief(case["input"])["filing_status"] for case in ALL_CASES}
        self.assertEqual(statuses, {"single", "mfj"})

    def test_every_case_has_exact_output_keys_and_types(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                expected = case["expected"]
                self.assertEqual(set(expected), set(OUTPUT_KEYS))
                self.assertIsInstance(expected["taxpayer_id"], str)
                self.assertIsInstance(expected["state_code"], str)
                self.assertIsInstance(expected["regime"], str)
                self.assertIsInstance(expected["state_tax"], (int, float))
                self.assertIsInstance(expected["local_tax"], (int, float))
                self.assertIsInstance(expected["total_state_local_tax"], (int, float))
                self.assertIsInstance(expected["effective_state_rate_pct"], (int, float))
                self.assertIsInstance(expected["marginal_state_rate_pct"], (int, float))
                self.assertIsInstance(expected["needs_multistate_escalation"], bool)

    def test_invariants_hold_on_every_case(self):
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                expected = case["expected"]
                self.assertLessEqual(
                    CHECK._dec_number(expected["effective_state_rate_pct"]),
                    CHECK._dec_number(expected["marginal_state_rate_pct"]),
                )
                self.assertEqual(
                    CHECK._dec_number(expected["total_state_local_tax"]),
                    CHECK._dec_number(expected["state_tax"] + expected["local_tax"]),
                )
                facts = parse_brief(case["input"])
                self.assertEqual(expected["needs_multistate_escalation"], facts["multi_state"])
                recomputed = compute_check(facts)
                self.assertEqual(
                    CHECK._dec_number(expected["state_tax"]),
                    CHECK._dec_number(recomputed["state_tax"]),
                )

    def test_no_heldout_answer_appears_in_skill_md(self):
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for case in HELDOUT_CASES:
            with self.subTest(case=case["id"]):
                expected = case["expected"]
                self.assertNotIn(expected["taxpayer_id"], skill_text)
                for key in ("state_tax", "local_tax", "total_state_local_tax"):
                    value = expected[key]
                    if abs(value) >= 100:
                        self.assertNotIn(f"{value:.2f}", skill_text)


class TestPackageContract(unittest.TestCase):
    def test_skill_md_contract(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 95)
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        for key in CARD_KEYS:
            self.assertIn(key, text)
        self.assertIn("TP-0000", text)
        self.assertIn("Example", text)

    def test_manifest_contract(self):
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "us-state-tax-router")
        self.assertEqual(manifest["max_params_b"], 3.0)
        self.assertEqual(manifest["temperature"], 0.0)
        self.assertIs(manifest["think"], False)
        self.assertEqual(manifest["max_attempts"], 3)
        self.assertEqual(manifest["max_tokens"], 512)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertIs(manifest["runtime_reads_input"], True)
        schema = manifest["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["properties"]), set(CARD_KEYS))
        self.assertEqual(set(schema["required"]), set(CARD_KEYS))
        self.assertEqual(schema["properties"]["filing_status"]["enum"], ["single", "mfj"])
        self.assertEqual(schema["properties"]["taxable_income"]["type"], "number")
        self.assertEqual(schema["properties"]["local_rate_pct"]["type"], "number")
        self.assertEqual(schema["properties"]["multi_state"]["type"], "boolean")
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(json.dumps(probes[0], sort_keys=True), json.dumps(probes[1], sort_keys=True))
        eval_payloads = {json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}
        eval_payloads |= {json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}
        for probe in probes:
            self.assertEqual(set(probe), set(CARD_KEYS))
            self.assertNotIn(json.dumps(probe, sort_keys=True), eval_payloads)
            out = json.loads(render(json.dumps(probe)))
            self.assertEqual(set(out), set(OUTPUT_KEYS))
        for key in CARD_KEYS:
            self.assertIn(key, manifest["bare_prompt"])


if __name__ == "__main__":
    unittest.main()
