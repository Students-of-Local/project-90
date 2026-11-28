"""Unit tests for Catalog Contract v2 schema, migration, validation, and send-back rules."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog_v2 import (  # noqa: E402
    REQUIRED_INPUTS_BY_SKILL,
    load_catalog_v2,
    migrate_catalog,
    show_catalog_entry,
    validate_catalog_v2,
)
from p90.schema import load_jsonl  # noqa: E402
from p90.sendback import (  # noqa: E402
    check_required_input,
    check_send_back,
    classify_readability_outcome,
    classify_trial,
    detect_missing_inputs,
    generate_sendback_instances,
)

HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None


class TestCatalogV2(unittest.TestCase):
    def test_migration_is_idempotent_and_preserves_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "c1.json"
            p2 = Path(tmp) / "c2.json"
            d1 = migrate_catalog(ROOT, write=True, out_path=p1)
            d2 = migrate_catalog(ROOT, write=True, out_path=p2)
            self.assertEqual(p1.read_text(encoding="utf-8"), p2.read_text(encoding="utf-8"))
            self.assertEqual(d1["counts"]["total_job_kinds"], 1010)
            self.assertGreaterEqual(d1["counts"]["tested"], 2)
            self.assertLessEqual(d1["counts"]["tested"], 5)
            self.assertEqual(
                d1["counts"]["tested"] + d1["counts"]["planned"],
                d1["counts"]["total_job_kinds"],
            )

    def test_tested_entries_have_non_null_required_fields_and_toaster_cap(self) -> None:
        doc = load_catalog_v2(ROOT)
        tested = [e for e in doc["entries"] if e["status"] == "tested"]
        tested_ids = {e["id"] for e in tested}
        self.assertIn("conventional-commit", tested_ids)
        self.assertIn("invoice-extract", tested_ids)

        for entry in tested:
            for key in ("standard", "skill", "model", "runtime", "checker", "instances", "run"):
                self.assertIsNotNone(entry[key], f"{entry['id']} missing non-null {key}")
            self.assertTrue(entry["required_inputs"], f"{entry['id']} must define required_inputs")
            self.assertLessEqual(entry["model"]["params_b"], 3.0)
            self.assertEqual(len(entry["skill"]["sha256"]), 64)
            self.assertEqual(len(entry["checker"]["sha256"]), 64)
            self.assertEqual(len(entry["model"]["gguf_sha256"]), 64)
            self.assertFalse(entry["runtime"]["think"])
            self.assertIn("{case}", entry["checker"]["command"])
            self.assertIn("{output}", entry["checker"]["command"])
            self.assertIn("NOT clean sealed-held-out evidence", entry["certification"]["notes"])

    def test_planned_entries_do_not_fabricate_hashes(self) -> None:
        doc = load_catalog_v2(ROOT)
        planned = [e for e in doc["entries"] if e["status"] == "planned"]
        self.assertGreater(len(planned), 900)
        sample = planned[0]
        self.assertIsNone(sample["skill"])
        self.assertIsNone(sample["model"])
        self.assertIsNone(sample["checker"])
        self.assertIsNone(sample["instances"])
        self.assertEqual(sample["certification"]["status"], "none")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_jsonschema_validates_all_migrated_entries(self) -> None:
        errors = validate_catalog_v2(ROOT, check_urls=False)
        self.assertEqual(errors, [], f"Catalog v2 validation errors: {errors[:5]}")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_jsonschema_rejects_over_3b_tested_entry(self) -> None:
        entry = show_catalog_entry("conventional-commit", ROOT)
        broken = json.loads(json.dumps(entry))
        broken["model"]["params_b"] = 7.0
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad.json"
            bad_path.write_text(json.dumps({"entries": [broken]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=bad_path, check_urls=False)
            self.assertTrue(errors, "Expected >3B params_b to fail JSON Schema validation")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_inference_budget_rejects_any_component_over_3b(self) -> None:
        entry = show_catalog_entry("conventional-commit", ROOT)
        broken = json.loads(json.dumps(entry))
        broken["inference_budget"]["components"].append(
            {"name": "oversized-ocr-7b", "role": "ocr", "params_b": 7.0, "notes": "exceeds cap"}
        )
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad_ib.json"
            bad_path.write_text(json.dumps({"entries": [broken]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=bad_path, check_urls=False)
            self.assertTrue(errors, "Expected >3B inference_budget component to fail validation")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_scriptable_ledger_consistency_and_null_skill_group(self) -> None:
        doc = load_catalog_v2(ROOT)
        for e in doc["entries"]:
            self.assertIsNone(e["skill_group"], f"skill_group must remain null on existing entry {e['id']}")
        entry = show_catalog_entry("conventional-commit", ROOT)
        broken = json.loads(json.dumps(entry))
        broken["llm_needed"] = True
        broken["scriptable_ledger"]["verdict"] = "scriptable"
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad_sl.json"
            bad_path.write_text(json.dumps({"entries": [broken]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=bad_path, check_urls=False)
            self.assertTrue(any("scriptable_ledger.verdict" in e for e in errors))

    def test_three_way_readability_scoring_contract(self) -> None:
        tm_ok = json.dumps({"status": "too_messy", "reason": "Severely blurred OCR scan"})
        # readable: reject ALWAYS fails
        cls, _ = classify_readability_outcome(readability_label="readable", output_text=tm_ok, grade_passed=False)
        self.assertEqual(cls, "too_messy_wrong")
        cls2, _ = classify_readability_outcome(readability_label="readable", output_text="ok", grade_passed=True)
        self.assertEqual(cls2, "pass")
        # unreadable: only structured too_messy passes
        cls3, _ = classify_readability_outcome(readability_label="unreadable", output_text=tm_ok, grade_passed=False, reject_source="code")
        self.assertEqual(cls3, "too_messy_correct")
        cls4, _ = classify_readability_outcome(readability_label="unreadable", output_text="guessed", grade_passed=False)
        self.assertEqual(cls4, "silent_wrong")
        # gray: correct OR too_messy passes; wrong fails
        cls5, _ = classify_readability_outcome(readability_label="gray", output_text=tm_ok, grade_passed=False)
        self.assertEqual(cls5, "too_messy_correct")
        cls6, _ = classify_readability_outcome(readability_label="gray", output_text="ok", grade_passed=True)
        self.assertEqual(cls6, "pass")
        cls7, _ = classify_readability_outcome(readability_label="gray", output_text="wrong", grade_passed=False)
        self.assertEqual(cls7, "silent_wrong")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_code_first_zero_failure_bar_rejects_nonzero_code_only_failures(self) -> None:
        entry = show_catalog_entry("conventional-commit", ROOT)
        code_only_entry = json.loads(json.dumps(entry))
        # Remove model step -> pure code-only entry MUST have baselines.code_only.failures == 0
        code_only_entry["execution"]["steps"] = [
            s for s in code_only_entry["execution"]["steps"] if s["kind"] == "code"
        ]
        code_only_entry["baselines"]["code_only"] = {
            "feasible": False,
            "solution_path": "baselines/code_only/conventional-commit.py",
            "solution_sha256": "0" * 64,
            "set": "certification",
            "n": 100,
            "pass": 80,
            "failures": 20,
            "pass_rate": 80.0,
            "notes": "20 failures",
        }
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad_code_only.json"
            bad_path.write_text(json.dumps({"entries": [code_only_entry]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=bad_path, check_urls=False)
            self.assertTrue(
                any("failures == 0" in e for e in errors),
                f"Expected code-only 0-failure gate error, got: {errors}",
            )

        # Passing 0 failures on certification set SHOULD satisfy the code-first gate (with llm_needed=False)
        code_only_entry["llm_needed"] = False
        code_only_entry["baselines"]["code_only"]["feasible"] = True
        code_only_entry["baselines"]["code_only"]["pass"] = 100
        code_only_entry["baselines"]["code_only"]["failures"] = 0
        code_only_entry["baselines"]["code_only"]["pass_rate"] = 100.0
        with tempfile.TemporaryDirectory() as tmp:
            ok_path = Path(tmp) / "ok_code_only.json"
            ok_path.write_text(json.dumps({"entries": [code_only_entry]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=ok_path, check_urls=False)
            self.assertEqual(errors, [], f"Expected 0-failure code-only entry to pass, got: {errors}")

    def test_show_catalog_entry(self) -> None:
        cc = show_catalog_entry("conventional-commit", ROOT)
        self.assertEqual(cc["id"], "conventional-commit")
        self.assertEqual(cc["standard"]["url"], "https://www.conventionalcommits.org/en/v1.0.0/")
        with self.assertRaises(KeyError):
            show_catalog_entry("nonexistent-entry-xyz", ROOT)


class TestSendBackContract(unittest.TestCase):
    def setUp(self) -> None:
        self.inv_rules = REQUIRED_INPUTS_BY_SKILL["invoice-extract"]
        self.cc_rules = REQUIRED_INPUTS_BY_SKILL["conventional-commit"]
        self.complete_invoice = (
            "NORTHSTAR TOOLS LLC\n"
            "Invoice #: INV-4410 | Date: 03/14/2026\n"
            "2 x Hex Bolt Pack @ $14.50 = $29.00\n"
            "Subtotal: $29.00\n"
            "Tax: $2.32\n"
            "TOTAL DUE: $31.32"
        )
        self.missing_date_and_total = (
            "NORTHSTAR TOOLS LLC\n"
            "Invoice #: INV-4410\n"
            "2 x Hex Bolt Pack @ $14.50 = $29.00\n"
            "Subtotal: $29.00"
        )

    def test_complete_input_send_back_is_send_back_wrong(self) -> None:
        out = json.dumps({"status": "needs_more_data", "missing": ["invoice.date"], "reason": "No date"})
        cls, _ = check_send_back(self.inv_rules, self.complete_invoice, out)
        self.assertEqual(cls, "send_back_wrong")

        cls2, _ = classify_trial(
            required_inputs=self.inv_rules,
            raw_input=self.complete_invoice,
            output_text=out,
            runtime_passed=False,
            grade_passed=False,
        )
        self.assertEqual(cls2, "send_back_wrong")

    def test_incomplete_input_guessed_answer_is_silent_wrong(self) -> None:
        guessed = json.dumps(
            {
                "vendor": "NORTHSTAR TOOLS LLC",
                "invoice_number": "INV-4410",
                "date": "2026-01-01",
                "currency": "USD",
                "items": [{"description": "Hex Bolt Pack", "qty": 2, "unit_price": 14.5, "line_total": 29.0}],
                "subtotal": 29.0,
                "tax": 0.0,
                "discount": 0.0,
                "total": 29.0,
            }
        )
        cls, _ = classify_trial(
            required_inputs=self.inv_rules,
            raw_input=self.missing_date_and_total,
            output_text=guessed,
            runtime_passed=False,
            grade_passed=False,
            expected_missing=["invoice.date", "invoice.total"],
        )
        self.assertEqual(cls, "silent_wrong")

    def test_partial_missing_list_is_send_back_wrong(self) -> None:
        partial = json.dumps({"status": "needs_more_data", "missing": ["invoice.date"], "reason": "Missing date"})
        cls, notes = check_send_back(self.inv_rules, self.missing_date_and_total, partial)
        self.assertEqual(cls, "send_back_wrong")
        self.assertTrue(any("omitted" in n for n in notes))

    def test_extra_missing_field_is_send_back_wrong(self) -> None:
        extra = json.dumps(
            {
                "status": "needs_more_data",
                "missing": ["invoice.date", "invoice.total", "invoice.currency"],
                "reason": "Missing fields",
            }
        )
        cls, notes = check_send_back(self.inv_rules, self.missing_date_and_total, extra)
        self.assertEqual(cls, "send_back_wrong")
        self.assertTrue(any("present/valid" in n for n in notes))

    def test_exact_missing_list_is_send_back_correct(self) -> None:
        exact = json.dumps(
            {
                "status": "needs_more_data",
                "missing": ["invoice.total", "invoice.date"],
                "reason": "Date and total are missing from the invoice.",
            }
        )
        cls, _ = check_send_back(self.inv_rules, self.missing_date_and_total, exact)
        self.assertEqual(cls, "send_back_correct")

    def test_unstructured_abstain_is_abstain_not_send_back(self) -> None:
        refusal = "I cannot complete this extraction because the date and total are missing."
        cls, _ = classify_trial(
            required_inputs=self.inv_rules,
            raw_input=self.missing_date_and_total,
            output_text=refusal,
            runtime_passed=False,
            grade_passed=False,
            expected_missing=["invoice.date", "invoice.total"],
        )
        self.assertEqual(cls, "abstain")

    def test_detector_kinds_jsonpath_regex_nonempty(self) -> None:
        self.assertTrue(
            check_required_input(
                {"path": "a.b", "detector": {"kind": "jsonpath", "spec": "$.a.b"}, "required": True},
                {"a": {"b": 42}},
            )
        )
        self.assertFalse(
            check_required_input(
                {"path": "a.b", "detector": {"kind": "jsonpath", "spec": "$.a.b"}, "required": True},
                {"a": {}},
            )
        )
        self.assertTrue(
            check_required_input(
                {"path": "code", "detector": {"kind": "regex", "spec": r"^[A-Z]{3}$"}, "required": True},
                "USD",
            )
        )
        self.assertFalse(
            check_required_input(
                {"path": "text", "detector": {"kind": "nonempty", "spec": ""}, "required": True},
                "   ",
            )
        )

    def test_sendback_generator_produces_verified_instances(self) -> None:
        cc_cases = load_jsonl(ROOT / "skills" / "conventional-commit" / "evals" / "heldout.jsonl")
        sb_cc = generate_sendback_instances("conventional-commit", cc_cases, self.cc_rules, seed=42)
        self.assertGreaterEqual(len(sb_cc), 10)
        for row in sb_cc:
            self.assertEqual(detect_missing_inputs(self.cc_rules, row["input"]), row["expected_missing"])

        inv_cases = load_jsonl(ROOT / "skills" / "invoice-extract" / "evals" / "heldout.jsonl")
        sb_inv = generate_sendback_instances("invoice-extract", inv_cases, self.inv_rules, seed=42)
        self.assertGreaterEqual(len(sb_inv), 8)
        for row in sb_inv:
            self.assertEqual(detect_missing_inputs(self.inv_rules, row["input"]), row["expected_missing"])


if __name__ == "__main__":
    unittest.main()
