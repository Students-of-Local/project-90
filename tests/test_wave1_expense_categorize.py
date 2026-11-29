"""Unit tests for the Wave 1 expense-categorize Project 90 skill.

Covers Stage 1 security scanning, schema/manifest gates, SKILL.md constraints,
scripts/render.py, scripts/check.py (runtime & grade across all golden dev and
heldout cases plus realistic failure modes), and strict dev/heldout disjointness.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_DIR = ROOT / "skills" / "expense-categorize"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"

ALLOWED_CATEGORIES = (
    "software_saas",
    "travel",
    "meals",
    "office_supplies",
    "utilities_telecom",
    "payroll_contractors",
    "groceries_personal",
    "taxes_fees",
)


def _student_json_from_expected(case: dict[str, Any]) -> str:
    return json.dumps(
        {
            "transactions": [
                {
                    "id": tx["id"],
                    "category": tx["category"],
                    "tax_deductible": tx["tax_deductible"],
                }
                for tx in case["expected"]["transactions"]
            ]
        },
        ensure_ascii=False,
    )


def _extract_csv_rows(input_text: str) -> list[list[str]]:
    lines = input_text.splitlines()
    start = 0 if lines[0].strip().lower().startswith("id,") else 1
    body_lines = [ln for ln in lines[start:] if ln.strip() and not ln.strip().lower().startswith("statement total:")]
    parsed = list(csv.reader(body_lines))
    return parsed[1:]


class TestWave1ExpenseCategorize(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = load_skill("expense-categorize", ROOT)
        self.dev_cases = load_jsonl(self.spec.dev_path)
        self.heldout_cases = load_jsonl(self.spec.heldout_path)

    def test_security_scan_and_skill_schema_pass(self) -> None:
        report = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(report.passed, f"Security scan failed: {report.findings}")
        self.assertEqual(report.findings, [])

        val_errors = validate_skill("expense-categorize", ROOT)
        self.assertEqual(val_errors, [], f"Schema validation failed: {val_errors}")

        m = self.spec.manifest
        self.assertEqual(m["id"], "expense-categorize")
        self.assertEqual(m["domain"], "personal-finance")
        self.assertEqual(m["fulfills"], ["expense-categorize"])
        self.assertEqual(m["max_params_b"], 3.0)
        self.assertEqual(m["max_attempts"], 3)
        self.assertEqual(m["temperature"], 0.1)
        self.assertEqual(m["max_tokens"], 768)
        self.assertIs(m["think"], False)
        self.assertEqual(m["renderer"], "scripts/render.py")
        self.assertEqual(m["checker"], "scripts/check.py")
        self.assertTrue(isinstance(m["bare_prompt"], str) and len(m["bare_prompt"]) > 40)

    def test_skill_md_line_limit_and_no_backticks(self) -> None:
        text = self.spec.skill_md_path.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 120, f"SKILL.md has {len(lines)} lines (limit 120)")
        self.assertNotIn("```", text, "SKILL.md must contain zero triple backticks")

    def test_renderer_joins_amounts_and_handles_messy_formats(self) -> None:
        case = self.dev_cases[3]  # dev-04 includes ($189.40) parenthetical refund
        student_raw = _student_json_from_expected(case)
        res = run_renderer(RENDERER, student_raw, {"id": case["id"], "input": case["input"]})
        self.assertTrue(res.passed, res.output)
        rendered = json.loads(res.output)
        self.assertEqual(set(rendered["category_totals"].keys()), set(ALLOWED_CATEGORIES))
        self.assertEqual(rendered, case["expected"])

    def test_renderer_rejects_bad_student_outputs(self) -> None:
        case = self.dev_cases[0]
        payload = {"id": case["id"], "input": case["input"]}

        bad_fences = run_renderer(RENDERER, "```json\n{\"transactions\": []}\n```", payload)
        self.assertFalse(bad_fences.passed)
        self.assertIn("FIX:", bad_fences.output)

        bad_extra_key = run_renderer(
            RENDERER,
            json.dumps({"transactions": [], "statement_total": 0.0}),
            payload,
        )
        self.assertFalse(bad_extra_key.passed)
        self.assertIn("ONLY the key `transactions`", bad_extra_key.output)

        good_items = json.loads(_student_json_from_expected(case))["transactions"]
        bad_cat = [{"id": tx["id"], "category": "marketing_ads", "tax_deductible": tx["tax_deductible"]} for tx in good_items]
        res_cat = run_renderer(RENDERER, json.dumps({"transactions": bad_cat}), payload)
        self.assertFalse(res_cat.passed)
        self.assertIn("invalid category", res_cat.output)

        bad_bool = [
            {**tx, "tax_deductible": "true" if i == 0 else tx["tax_deductible"]}
            for i, tx in enumerate(good_items)
        ]
        res_bool = run_renderer(RENDERER, json.dumps({"transactions": bad_bool}), payload)
        self.assertFalse(res_bool.passed)
        self.assertIn("boolean", res_bool.output)

        res_missing = run_renderer(RENDERER, json.dumps({"transactions": good_items[:-1]}), payload)
        self.assertFalse(res_missing.passed)
        self.assertIn("Missing transaction id(s)", res_missing.output)

        res_dup = run_renderer(RENDERER, json.dumps({"transactions": good_items + [good_items[0]]}), payload)
        self.assertFalse(res_dup.passed)
        self.assertIn("Duplicate transaction id(s)", res_dup.output)

        res_nocase = run_renderer(RENDERER, _student_json_from_expected(case), None)
        self.assertFalse(res_nocase.passed)
        self.assertIn("--case", res_nocase.output)

    def test_checker_runtime_positive_and_negative_modes(self) -> None:
        case = self.dev_cases[0]
        runtime_case = {"id": case["id"], "input": case["input"]}
        golden_out = json.dumps(case["expected"])

        ok = run_checker(CHECKER, "runtime", runtime_case, golden_out)
        self.assertTrue(ok.passed, ok.output)

        # 1. Bad category
        bad_cat = json.loads(golden_out)
        bad_cat["transactions"][0]["category"] = "advertising"
        r1 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_cat))
        self.assertFalse(r1.passed)
        self.assertIn("invalid category", r1.output)

        # 2. Missing row ID
        bad_missing_id = json.loads(golden_out)
        bad_missing_id["transactions"] = bad_missing_id["transactions"][:-1]
        r2 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_missing_id))
        self.assertFalse(r2.passed)
        self.assertIn("Missing transaction id(s)", r2.output)

        # 3. Math mismatch (category_totals and total_deductible disagree)
        bad_math = json.loads(golden_out)
        bad_math["category_totals"]["software_saas"] = 999.99
        bad_math["total_deductible"] = 999.99
        r3 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_math))
        self.assertFalse(r3.passed)
        self.assertIn("category_totals.software_saas", r3.output)

        # 4. Statement total mismatch (and flipped refund sign)
        bad_stmt = json.loads(golden_out)
        bad_stmt["statement_total"] = round(bad_stmt["statement_total"] + 10.0, 2)
        r4 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_stmt))
        self.assertFalse(r4.passed)
        self.assertIn("Statement Total", r4.output)

        # 5. Groceries marked deductible (policy invariant)
        bad_groc = json.loads(golden_out)
        for tx in bad_groc["transactions"]:
            if tx["category"] == "groceries_personal":
                tx["tax_deductible"] = True
                amt = tx["amount"]
                bad_groc["total_deductible"] = round(bad_groc["total_deductible"] + amt, 2)
                bad_groc["total_non_deductible"] = round(bad_groc["total_non_deductible"] - amt, 2)
                break
        r5 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_groc))
        self.assertFalse(r5.passed)
        self.assertIn("groceries_personal", r5.output)
        self.assertIn('"tax_deductible": false', r5.output)

        # 6. Business software_saas marked non-deductible
        bad_saas = json.loads(golden_out)
        saas_tx = bad_saas["transactions"][0]
        self.assertEqual(saas_tx["category"], "software_saas")
        saas_tx["tax_deductible"] = False
        bad_saas["total_deductible"] = round(bad_saas["total_deductible"] - saas_tx["amount"], 2)
        bad_saas["total_non_deductible"] = round(bad_saas["total_non_deductible"] + saas_tx["amount"], 2)
        r6 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_saas))
        self.assertFalse(r6.passed)
        self.assertIn("software_saas", r6.output)
        self.assertIn('"tax_deductible": true', r6.output)

        # 7. Missing category key in category_totals
        bad_keys = json.loads(golden_out)
        del bad_keys["category_totals"]["travel"]
        r7 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_keys))
        self.assertFalse(r7.passed)
        self.assertIn("missing category key(s): travel", r7.output)

        # 8. Flipped sign on refund row amount
        bad_refund = json.loads(golden_out)
        for tx in bad_refund["transactions"]:
            if tx["amount"] < 0:
                tx["amount"] = abs(tx["amount"])
                break
        r8 = run_checker(CHECKER, "runtime", runtime_case, json.dumps(bad_refund))
        self.assertFalse(r8.passed)
        self.assertIn("does not match CSV amount", r8.output)

    def test_all_golden_dev_and_heldout_cases_render_and_pass_grade(self) -> None:
        for split_name, cases in (("dev", self.dev_cases), ("heldout", self.heldout_cases)):
            for case in cases:
                with self.subTest(split=split_name, case_id=case["id"]):
                    student_raw = _student_json_from_expected(case)
                    rendered = run_renderer(RENDERER, student_raw, {"id": case["id"], "input": case["input"]})
                    self.assertTrue(rendered.passed, f"{case['id']} render failed: {rendered.output}")
                    grade = run_checker(CHECKER, "grade", case, rendered.output)
                    self.assertTrue(grade.passed, f"{case['id']} grade failed: {grade.output}")

    def test_grade_catches_semantic_tax_and_category_errors(self) -> None:
        # Case dev-01 has tx-106 = IRS USATAXPYMT 1040ES (taxes_fees, tax_deductible: false)
        case = self.dev_cases[0]
        wrong_tax = json.loads(json.dumps(case["expected"]))
        tax_tx = next(t for t in wrong_tax["transactions"] if t["id"] == "tx-106")
        tax_tx["tax_deductible"] = True
        wrong_tax["total_deductible"] = round(wrong_tax["total_deductible"] + tax_tx["amount"], 2)
        wrong_tax["total_non_deductible"] = round(wrong_tax["total_non_deductible"] - tax_tx["amount"], 2)

        # Passes runtime (taxes_fees allows both true/false), MUST fail grade!
        rt = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, json.dumps(wrong_tax))
        self.assertTrue(rt.passed, rt.output)
        gr = run_checker(CHECKER, "grade", case, json.dumps(wrong_tax))
        self.assertFalse(gr.passed)
        self.assertIn("tax_deductible", gr.output)

    def test_strict_dataset_size_disjointness_and_category_variety(self) -> None:
        self.assertGreaterEqual(len(self.dev_cases), 25)
        self.assertGreaterEqual(len(self.heldout_cases), 20)

        def collect_stats(cases: list[dict[str, Any]]) -> dict[str, Any]:
            case_ids: set[str] = set()
            input_hashes: set[str] = set()
            tx_ids: set[str] = set()
            merchants: set[str] = set()
            dates: set[str] = set()
            amounts: set[float] = set()
            categories: set[str] = set()
            tax_flags: set[bool] = set()
            refund_count = 0

            for c in cases:
                case_ids.add(c["id"])
                input_hashes.add(hashlib.sha256(c["input"].strip().encode("utf-8")).hexdigest())
                rows = _extract_csv_rows(c["input"])
                self.assertGreaterEqual(len(rows), 4, f"{c['id']} has < 4 rows")
                self.assertLessEqual(len(rows), 7, f"{c['id']} has > 7 rows")
                for r in rows:
                    tx_ids.add(r[0].strip())
                    dates.add(r[1].strip())
                    merchants.add(r[2].strip().lower())
                for tx in c["expected"]["transactions"]:
                    categories.add(tx["category"])
                    if tx["category"] == "taxes_fees":
                        tax_flags.add(tx["tax_deductible"])
                    amt = round(float(tx["amount"]), 2)
                    amounts.add(amt)
                    if amt < 0:
                        refund_count += 1
            return {
                "case_ids": case_ids,
                "input_hashes": input_hashes,
                "tx_ids": tx_ids,
                "merchants": merchants,
                "dates": dates,
                "amounts": amounts,
                "categories": categories,
                "tax_flags": tax_flags,
                "refund_count": refund_count,
            }

        dev_s = collect_stats(self.dev_cases)
        held_s = collect_stats(self.heldout_cases)

        self.assertEqual(dev_s["case_ids"] & held_s["case_ids"], set())
        self.assertEqual(dev_s["input_hashes"] & held_s["input_hashes"], set())
        self.assertEqual(dev_s["tx_ids"] & held_s["tx_ids"], set())
        self.assertEqual(dev_s["merchants"] & held_s["merchants"], set())
        self.assertEqual(dev_s["dates"] & held_s["dates"], set())
        self.assertEqual(dev_s["amounts"] & held_s["amounts"], set())

        self.assertEqual(dev_s["categories"], set(ALLOWED_CATEGORIES))
        self.assertEqual(held_s["categories"], set(ALLOWED_CATEGORIES))
        self.assertEqual(dev_s["tax_flags"], {True, False})
        self.assertEqual(held_s["tax_flags"], {True, False})
        self.assertGreaterEqual(dev_s["refund_count"], 5)
        self.assertGreaterEqual(held_s["refund_count"], 5)

        skill_md_lower = self.spec.skill_md_path.read_text(encoding="utf-8").lower()
        self.assertEqual({m for m in dev_s["merchants"] | held_s["merchants"] if m in skill_md_lower}, set())
        self.assertEqual({tid for tid in dev_s["tx_ids"] | held_s["tx_ids"] if tid in skill_md_lower}, set())
        self.assertEqual({dt for dt in dev_s["dates"] | held_s["dates"] if dt in skill_md_lower}, set())


if __name__ == "__main__":
    unittest.main()
