"""Unit tests for the txn-rule-categorize renderer and checker.

Proves every dev and held-out batch round-trips through the renderer to its expected report,
that the priority-ordered merchant rules hit all twelve closed categories and their known
traps, that refunds and large outflows drive the review flags and cashflow totals correctly,
and that realistic broken cards or wrong reports fail the runtime and grade layers.
"""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "txn-rule-categorize"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("txn_rule_categorize_render", SCRIPTS / "render.py")
CHECK = _load("txn_rule_categorize_check", SCRIPTS / "check.py")


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _card_from_input(text):
    batch = None
    lines = []
    in_block = False
    for line in text.splitlines():
        if line.upper().startswith("BATCH:"):
            batch = line.split(":", 1)[1].strip()
        elif line.strip().upper() == "TRANSACTIONS:":
            in_block = True
        elif in_block and line.strip():
            lines.append(line)
    return {"batch_id": batch, "txn_lines": lines}


def _render(card):
    rendered, fixes = RENDER.render_card_json(json.dumps(card))
    return (json.loads(rendered) if rendered is not None else None), fixes


def _txn(txn_id, merchant, amount, day="2026-06-01", date_text=None):
    return f"{txn_id} | {date_text or day} | {merchant} | {amount}"


def _batch(*lines, batch="BATCH-TEST"):
    return {"batch_id": batch, "txn_lines": list(lines)}


def _payload(*lines, batch="BATCH-TEST"):
    payload, fixes = _render(_batch(*lines, batch=batch))
    assert fixes == [] and payload is not None, fixes
    return payload


def _artifact(payload):
    return json.dumps(payload, ensure_ascii=False)


def _fresh(payload):
    return json.loads(_artifact(payload))


class RoundTripTests(unittest.TestCase):
    def test_dev_batches_round_trip_to_expected(self):
        for case in DEV_CASES:
            payload, fixes = _render(_card_from_input(case["input"]))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(payload, case["expected"], case["id"])

    def test_heldout_batches_round_trip_to_expected(self):
        for case in HELDOUT_CASES:
            payload, fixes = _render(_card_from_input(case["input"]))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(payload, case["expected"], case["id"])

    def test_every_expected_passes_runtime_and_grade(self):
        for case in ALL_CASES:
            output = _artifact(case["expected"])
            self.assertEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(CHECK.check_grade(case, output), [], case["id"])

    def test_split_sizes_are_ten_and_eighteen(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 18)
        self.assertEqual(len({c["id"] for c in ALL_CASES}), 28)
        self.assertEqual(len({c["input"] for c in ALL_CASES}), 28)
        self.assertEqual(len({_artifact(c["expected"]) for c in ALL_CASES}), 28)

    def test_render_is_deterministic(self):
        card = _card_from_input(ALL_CASES[0]["input"])
        first, _ = _render(card)
        second, _ = _render(card)
        self.assertEqual(_artifact(first), _artifact(second))


class AmountParsingTests(unittest.TestCase):
    def test_signed_money(self):
        self.assertEqual(RENDER._parse_amount("-45.00"), Decimal("-45.00"))
        self.assertEqual(RENDER._parse_amount("45.00"), Decimal("45.00"))
        self.assertEqual(RENDER._parse_amount("+45.00"), Decimal("45.00"))

    def test_currency_symbols_and_commas(self):
        self.assertEqual(RENDER._parse_amount("-$1,234.56"), Decimal("-1234.56"))
        self.assertEqual(RENDER._parse_amount("USD 1,000.00"), Decimal("1000.00"))
        self.assertEqual(RENDER._parse_amount("-USD 59.99"), Decimal("-59.99"))
        self.assertEqual(RENDER._parse_amount("USD59.99"), Decimal("59.99"))

    def test_parenthesized_amount_is_negative(self):
        self.assertEqual(RENDER._parse_amount("(145.50)"), Decimal("-145.50"))

    def test_one_decimal_and_whole_amounts(self):
        self.assertEqual(RENDER._parse_amount("7.5"), Decimal("7.50"))
        self.assertEqual(RENDER._parse_amount("12"), Decimal("12.00"))

    def test_zero_normalizes(self):
        self.assertEqual(RENDER.money(Decimal("-0.00")), "0.00")
        self.assertEqual(RENDER._parse_amount("-0.00"), Decimal("0.00"))

    def test_rejects_bad_amounts(self):
        for raw in ("", "  ", "NaN", "Infinity", "abc", "1.234", "1,23.00", "12.", ".50",
                    "1.2.3", "--5.00", "5.00cr", "(45.00)-", "1000000001.00"):
            with self.assertRaises(ValueError, msg=raw):
                RENDER._parse_amount(raw)

    def test_amount_fix_is_rule_only(self):
        with self.assertRaises(ValueError) as raised:
            RENDER._parse_amount("NaN")
        self.assertTrue(str(raised.exception).startswith("FIX:"))
        self.assertNotIn("NaN", str(raised.exception))


class CategoryTests(unittest.TestCase):
    def test_all_twelve_categories_are_reachable(self):
        samples = {
            "payroll": "Gusto Payroll",
            "cloud_infra": "DigitalOcean",
            "saas_software": "Figma",
            "travel_lodging": "Hyatt Place",
            "meals_dining": "Chipotle",
            "shipping_logistics": "FedEx",
            "office_supplies": "Staples",
            "utilities_telecom": "Verizon",
            "professional_services": "Deloitte",
            "marketing_ads": "Mailchimp",
            "bank_fees": "Late Payment Fee",
            "uncategorized": "Quillon Bay Books",
        }
        self.assertEqual(set(samples), set(RENDER.CATEGORY_ORDER))
        for category, merchant in samples.items():
            self.assertEqual(RENDER.categorize(merchant), category, merchant)

    def test_priority_traps(self):
        cases = {
            "Google Ads": "marketing_ads",
            "Google Cloud Platform": "cloud_infra",
            "Google Workspace": "saas_software",
            "Microsoft 365": "saas_software",
            "Microsoft Azure": "cloud_infra",
            "Amazon Web Services": "cloud_infra",
            "Amazon Marketplace": "office_supplies",
            "Uber Eats": "meals_dining",
            "Uber Trip": "travel_lodging",
            "FedEx Office Print": "shipping_logistics",
            "Office Depot": "office_supplies",
            "H&R Block": "professional_services",
        }
        for merchant, category in cases.items():
            self.assertEqual(RENDER.categorize(merchant), category, merchant)

    def test_fee_word_does_not_match_coffee(self):
        self.assertEqual(RENDER.categorize("Blue Bottle Coffee"), "meals_dining")
        self.assertEqual(RENDER.categorize("Monthly Account Fee"), "bank_fees")
        self.assertEqual(RENDER.categorize("Wire Fee"), "bank_fees")

    def test_case_and_spacing_do_not_change_category(self):
        for merchant in ("amazon web  services", "AMAZON WEB SERVICES", " Amazon Web Services "):
            self.assertEqual(RENDER.categorize(merchant), "cloud_infra", merchant)

    def test_every_rendered_category_is_in_the_enum(self):
        for case in ALL_CASES:
            for txn in case["expected"]["transactions"]:
                self.assertIn(txn["category"], RENDER.CATEGORY_ORDER, case["id"])

    def test_merchant_and_id_are_preserved_verbatim(self):
        payload = _payload(_txn("TX-1", "  Odd  Vendor Name  ", "-1.00"))
        self.assertEqual(payload["transactions"][0]["merchant"], "Odd  Vendor Name")


class ReviewTests(unittest.TestCase):
    def test_uncategorized_is_flagged(self):
        payload = _payload(_txn("TX-1", "Unknown Kite Shop", "-10.00"))
        self.assertEqual(payload["transactions"][0]["category"], "uncategorized")
        self.assertTrue(payload["transactions"][0]["needs_review"])
        self.assertEqual(payload["review_ids"], ["TX-1"])

    def test_large_outflow_is_flagged_at_the_threshold(self):
        payload = _payload(
            _txn("TX-1", "Gusto", "-4999.99"),
            _txn("TX-2", "Gusto", "-5000.00"),
            _txn("TX-3", "Gusto", "-5000.01"),
        )
        self.assertEqual([t["needs_review"] for t in payload["transactions"]], [False, True, True])
        self.assertEqual(payload["review_ids"], ["TX-2", "TX-3"])

    def test_large_refund_is_not_flagged(self):
        payload = _payload(_txn("TX-1", "Marriott", "5400.00"))
        self.assertFalse(payload["transactions"][0]["needs_review"])
        self.assertEqual(payload["review_ids"], [])

    def test_review_ids_follow_transaction_order(self):
        payload = _payload(
            _txn("TX-1", "Unknown Shop", "-5.00"),
            _txn("TX-2", "Staples", "-6.00"),
            _txn("TX-3", "Gusto", "-6000.00"),
        )
        self.assertEqual(payload["review_ids"], ["TX-1", "TX-3"])

    def test_counts_partition_the_transactions(self):
        payload = _payload(
            _txn("TX-1", "Unknown Shop", "-5.00"),
            _txn("TX-2", "Staples", "-6.00"),
            _txn("TX-3", "Gusto", "-7.00"),
        )
        self.assertEqual(payload["categorized_count"], 2)
        self.assertEqual(payload["uncategorized_count"], 1)


class TotalsTests(unittest.TestCase):
    def test_outflow_inflow_and_net(self):
        payload = _payload(
            _txn("TX-1", "Staples", "-100.00"),
            _txn("TX-2", "Staples", "25.50"),
            _txn("TX-3", "Gusto", "-40.00"),
        )
        self.assertEqual(payload["total_outflow"], "140.00")
        self.assertEqual(payload["total_inflow"], "25.50")
        self.assertEqual(payload["net_cashflow"], "-114.50")

    def test_category_totals_hold_outflows_only(self):
        payload = _payload(
            _txn("TX-1", "Staples", "-100.00"),
            _txn("TX-2", "Staples", "50.00"),
        )
        self.assertEqual(payload["category_totals"]["office_supplies"], "100.00")
        self.assertEqual(sum(Decimal(v) for v in payload["category_totals"].values()), Decimal("100.00"))

    def test_category_totals_are_sorted_with_every_key(self):
        payload = _payload(_txn("TX-1", "Staples", "-100.00"))
        keys = list(payload["category_totals"])
        self.assertEqual(keys, sorted(RENDER.CATEGORY_ORDER))
        self.assertEqual(set(keys), set(RENDER.CATEGORY_ORDER))
        for value in payload["category_totals"].values():
            self.assertRegex(value, r"^-?\d+\.\d{2}$")

    def test_zero_activity_is_exact(self):
        payload = _payload(_txn("TX-1", "Blue Bottle Coffee", "0.00"))
        self.assertEqual(payload["total_outflow"], "0.00")
        self.assertEqual(payload["total_inflow"], "0.00")
        self.assertEqual(payload["net_cashflow"], "0.00")
        self.assertEqual(payload["review_ids"], [])

    def test_exact_cent_arithmetic(self):
        payload = _payload(
            _txn("TX-1", "Staples", "-0.10"),
            _txn("TX-2", "Staples", "-0.20"),
        )
        self.assertEqual(payload["total_outflow"], "0.30")
        self.assertEqual(payload["net_cashflow"], "-0.30")


class LoadCardTests(unittest.TestCase):
    def test_accepts_minimal_card(self):
        batch, lines = RENDER.load_card(json.dumps(_batch(_txn("TX-1", "Staples", "-1.00"))))
        self.assertEqual((batch, len(lines)), ("BATCH-TEST", 1))

    def test_batch_id_is_trimmed(self):
        batch, _ = RENDER.load_card(json.dumps(_batch(_txn("TX-1", "Staples", "-1.00"), batch="  B-9  ")))
        self.assertEqual(batch, "B-9")

    def test_rejections(self):
        for raw in (
            "",
            "   ",
            "```json\n{}\n```",
            "<<<P90_MALFORMED>>>",
            "{}",
            "[]",
            json.dumps([]),
            json.dumps({"batch_id": "B", "txn_lines": []}),
            json.dumps({"batch_id": "", "txn_lines": ["a"]}),
            json.dumps({"batch_id": "B", "txn_lines": "one line"}),
            json.dumps({"batch_id": "B", "txn_lines": [1]}),
            json.dumps({"batch_id": "B"}),
            json.dumps({"batch_id": "B", "txn_lines": ["a"], "extra": True}),
        ):
            with self.assertRaises(ValueError, msg=raw):
                RENDER.load_card(raw)

    def test_line_rejections(self):
        for raw in (
            "one | 2026-01-01 | Merchant",
            "one | 2026-02-30 | Merchant | -1.00",
            "one | 2026-1-1 | Merchant | -1.00",
            "one | 2026-01-01 | Merchant | 1.234",
            "one | 2026-01-01 |  | -1.00",
            " | 2026-01-01 | Merchant | -1.00",
            "one | 2026-01-01 | Merchant | NaN",
        ):
            rendered, fixes = RENDER.render_card_json(
                json.dumps({"batch_id": "B", "txn_lines": [raw]})
            )
            self.assertIsNone(rendered, raw)
            self.assertTrue(fixes[0].startswith("FIX:"), raw)

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(ValueError) as raised:
            RENDER.render("B", [_txn("TX-1", "Staples", "-1.00"), _txn("TX-1", "Gusto", "-2.00")])
        self.assertTrue(str(raised.exception).startswith("FIX:"))

    def test_fix_lines_are_rule_only(self):
        with self.assertRaises(ValueError) as raised:
            RENDER.render("B", [_txn("TX-1", "Staples", "NaN")])
        text = str(raised.exception)
        self.assertTrue(text.startswith("FIX:"))
        self.assertNotIn("NaN", text)


class RuntimeTests(unittest.TestCase):
    def test_accepts_rendered_payload(self):
        payload = _payload(_txn("TX-1", "Staples", "-100.00"), _txn("TX-2", "Zephyr Shop", "-5.00"))
        self.assertEqual(CHECK.check_runtime("", _artifact(payload)), [])

    def test_rejects_bad_envelopes(self):
        for raw in ("", "   ", "```json\n{}\n```", "not json", "[]", "{}", '{"batch_id": "B"}'):
            self.assertTrue(CHECK.check_runtime("", raw), raw)

    def test_rejects_wrong_shapes_and_values(self):
        good = _payload(
            _txn("TX-1", "Staples", "-100.00"),
            _txn("TX-2", "Zephyr Shop", "-5.00"),
            _txn("TX-3", "Staples", "20.00"),
        )
        mutations = (
            lambda p: p.pop("transactions"),
            lambda p: p.__setitem__("extra", 1),
            lambda p: p.__setitem__("batch_id", 5),
            lambda p: p.__setitem__("transactions", []),
            lambda p: p["transactions"][0].__setitem__("category", "groceries"),
            lambda p: p["transactions"][0].__setitem__("amount", "100"),
            lambda p: p["transactions"][0].__setitem__("amount", "-0.00"),
            lambda p: p["transactions"][0].__setitem__("needs_review", True),
            lambda p: p["transactions"][1].__setitem__("needs_review", False),
            lambda p: p["transactions"][0].__setitem__("date", "2026-13-01"),
            lambda p: p["transactions"][0].__setitem__("extra", 1),
            lambda p: p["transactions"][1].__setitem__("id", "TX-1"),
            lambda p: p.__setitem__("total_outflow", "125.01"),
            lambda p: p.__setitem__("total_inflow", "0.00"),
            lambda p: p.__setitem__("net_cashflow", "-80.00"),
            lambda p: p["category_totals"].__setitem__("office_supplies", "99.00"),
            lambda p: p["category_totals"].pop("bank_fees"),
            lambda p: p.__setitem__("review_ids", ["TX-3"]),
            lambda p: p.__setitem__("review_ids", ["TX-3", "TX-2"]),
            lambda p: p.__setitem__("categorized_count", 3),
            lambda p: p.__setitem__("uncategorized_count", 2),
            lambda p: p.__setitem__("categorized_count", True),
        )
        for mutate in mutations:
            payload = _fresh(good)
            mutate(payload)
            self.assertTrue(CHECK.check_runtime("", _artifact(payload)), payload)

    def test_rejects_net_that_does_not_match(self):
        payload = _fresh(_payload(_txn("TX-1", "Staples", "-100.00")))
        payload["net_cashflow"] = "-100.01"
        self.assertIn("net_cashflow", " ".join(CHECK.check_runtime("", _artifact(payload))))

    def test_rejects_total_that_does_not_match_transactions(self):
        payload = _fresh(_payload(_txn("TX-1", "Staples", "-100.00")))
        payload["total_outflow"] = "100.01"
        self.assertTrue(CHECK.check_runtime("", _artifact(payload)))

    def test_rejects_category_total_outflow_mismatch(self):
        payload = _fresh(_payload(_txn("TX-1", "Staples", "-100.00")))
        payload["category_totals"]["office_supplies"] = "60.00"
        self.assertTrue(CHECK.check_runtime("", _artifact(payload)))


class GradeTests(unittest.TestCase):
    def case(self):
        payload = _payload(
            _txn("TX-1", "Staples", "-100.00"),
            _txn("TX-2", "Zephyr Shop", "-5.00"),
        )
        return {"input": "", "expected": payload}

    def test_exact_output_passes(self):
        case = self.case()
        self.assertEqual(CHECK.check_grade(case, _artifact(case["expected"])), [])

    def test_expected_as_json_string_passes(self):
        case = self.case()
        case["expected"] = _artifact(case["expected"])
        self.assertEqual(CHECK.check_grade(case, case["expected"]), [])

    def test_wrong_field_fails(self):
        case = self.case()
        for mutate in (
            lambda p: p.__setitem__("net_cashflow", "0.00"),
            lambda p: p["category_totals"].__setitem__("office_supplies", "1.00"),
            lambda p: p["transactions"][0].__setitem__("category", "bank_fees"),
            lambda p: p.__setitem__("review_ids", []),
        ):
            payload = _fresh(case["expected"])
            mutate(payload)
            self.assertTrue(CHECK.check_grade(case, _artifact(payload)), payload)

    def test_missing_or_extra_key_fails(self):
        case = self.case()
        payload = _fresh(case["expected"])
        payload.pop("batch_id")
        self.assertTrue(CHECK.check_grade(case, _artifact(payload)))

    def test_cross_case_report_fails(self):
        case = self.case()
        other = _payload(_txn("TX-9", "Gusto", "-1.00"), batch="BATCH-OTHER")
        self.assertTrue(CHECK.check_grade(case, _artifact(other)))


class SkillContractTests(unittest.TestCase):
    def test_skill_md_budget_and_style(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 95)
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertIn("PLACEHOLDER ONLY", text)

    def test_manifest_contract(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "txn-rule-categorize")
        self.assertEqual(manifest["max_params_b"], 3.0)
        self.assertEqual(manifest["temperature"], 0.0)
        self.assertFalse(manifest["think"])
        self.assertEqual(manifest["max_attempts"], 3)
        self.assertEqual(manifest["max_tokens"], 768)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertTrue(manifest["runtime_reads_input"])
        schema = manifest["output_schema"]
        self.assertEqual(schema["required"], ["batch_id", "txn_lines"])
        self.assertFalse(schema["additionalProperties"])
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        outputs = {_artifact(_render(probe)[0]) for probe in probes}
        self.assertEqual(len(outputs), 2)

    def test_scripts_use_the_stdlib_only(self):
        for path in SCRIPTS.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("subprocess", source)
            self.assertNotIn("urllib", source)
            self.assertNotIn("socket", source)
            self.assertNotIn("os.", source)


class CliTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(["python3", *args], capture_output=True, text=True, check=False)

    def test_render_then_check_round_trip(self):
        case = HELDOUT_CASES[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card_file = root / "card.json"
            output_file = root / "output.json"
            case_file = root / "case.json"
            card_file.write_text(json.dumps(_card_from_input(case["input"])), encoding="utf-8")
            case_file.write_text(json.dumps(case), encoding="utf-8")
            rendered = self._run(str(SCRIPTS / "render.py"), "--input", str(card_file))
            self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
            output_file.write_text(rendered.stdout, encoding="utf-8")
            runtime = self._run(
                str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(output_file)
            )
            grade = self._run(
                str(SCRIPTS / "check.py"), "grade", "--case", str(case_file), "--output", str(output_file)
            )
            self.assertEqual(runtime.returncode, 0, runtime.stdout)
            self.assertEqual(grade.returncode, 0, grade.stdout)

    def test_render_rejects_empty_card_with_fix(self):
        with tempfile.TemporaryDirectory() as tmp:
            card_file = Path(tmp) / "card.json"
            card_file.write_text("", encoding="utf-8")
            done = self._run(str(SCRIPTS / "render.py"), "--input", str(card_file))
            self.assertEqual(done.returncode, 1)
            self.assertIn("FIX:", done.stdout)
            self.assertNotIn("Traceback", done.stdout + done.stderr)

    def test_check_rejects_wrong_report(self):
        case = DEV_CASES[0]
        with tempfile.TemporaryDirectory() as tmp:
            case_file = Path(tmp) / "case.json"
            output_file = Path(tmp) / "output.json"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            output_file.write_text("{}", encoding="utf-8")
            runtime = self._run(
                str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(output_file)
            )
            grade = self._run(
                str(SCRIPTS / "check.py"), "grade", "--case", str(case_file), "--output", str(output_file)
            )
            self.assertEqual(runtime.returncode, 1)
            self.assertEqual(grade.returncode, 1)
            self.assertIn("FIX:", runtime.stdout)
            self.assertNotIn("Traceback", runtime.stdout + grade.stdout)


if __name__ == "__main__":
    unittest.main()
