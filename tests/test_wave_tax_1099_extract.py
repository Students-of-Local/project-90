"""Comprehensive unit tests for Project 90 skill `tax-1099-extract`."""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "tax-1099-extract"
SKILL_DIR = ROOT / "skills" / SKILL_ID
GEN_PATH = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"
TEST_PATH = Path(__file__).resolve()

FORBIDDEN_IDENTIFIERS = (
    "dono" + "van",
    "ba" + "ney",
    "dba" + "ney",
    "ban" + "ey75",
    "par" + "ish1",
    "rec" + "tory1",
    "cha" + "pel1",
    "mag" + "nus",
    "pol" + "ycarp",
    "hel" + "ives",
)


def _load_generator_module():
    spec = importlib.util.spec_from_file_location("tax_1099_extract_gen", GEN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _expected_to_flat_raw(expected: dict) -> str:
    """Convert an expected record into the minimal flat JSON shape LFM3 outputs."""
    box_map = {item["box"]: item["amount"] for item in expected["boxes"]}
    payload = {
        "form_type": expected["form_type"],
        "tax_year": expected["tax_year"],
        "payer_name": expected["payer_name"],
        "box_1": f"${box_map.get(1, 0.0):,.2f}",
        "box_2": f"${box_map.get(2, 0.0):,.2f}",
        "box_3": f"${box_map.get(3, 0.0):,.2f}",
        "box_4": f"${box_map.get(4, 0.0):,.2f}",
        "box_5": f"${box_map.get(5, 0.0):,.2f}",
        "box_8": f"${box_map.get(8, 0.0):,.2f}",
    }
    return json.dumps(payload, ensure_ascii=False)


class TestTax1099Extract(unittest.TestCase):
    renderer = SKILL_DIR / "scripts" / "render.py"
    checker = SKILL_DIR / "scripts" / "check.py"

    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")

    def test_security_scan_and_schema_validation(self) -> None:
        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Security scan findings: {rep.findings}")
        self.assertEqual(rep.findings, [])

        errs = validate_skill(SKILL_ID, ROOT)
        self.assertEqual(errs, [], f"Skill validation errors: {errs}")

    def test_skill_md_constraints_and_positive_rules(self) -> None:
        skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = skill_md.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md has {len(lines)} lines (expected <= 95)")
        self.assertLessEqual(len(lines), 120)
        self.assertNotIn("```", skill_md, "SKILL.md must not contain triple backticks")
        self.assertIsNone(
            re.search(r"\b(?:never|do\s+not|don't|must\s+not)\b", skill_md, re.I),
            "SKILL.md must use positive phrasing without never/do not/must not",
        )

    def test_manifest_contract_and_schemas(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "personal-finance")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["fulfills"], [SKILL_ID])
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertIs(manifest["think"], False)
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertGreater(len(manifest["bare_prompt"]), 40)
        self.assertIn("output_schema", manifest)
        self.assertIn("bare_output_schema", manifest)
        self.assertNotEqual(manifest["output_schema"], manifest["bare_output_schema"])
        self.assertNotIn("minLength", json.dumps(manifest["output_schema"]))
        self.assertNotIn("minLength", json.dumps(manifest["bare_output_schema"]))

    def test_zero_forbidden_identifiers_across_all_owned_files(self) -> None:
        files_to_check = [
            SKILL_DIR / "manifest.json",
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "scripts" / "render.py",
            SKILL_DIR / "scripts" / "check.py",
            SKILL_DIR / "evals" / "dev.jsonl",
            SKILL_DIR / "evals" / "heldout.jsonl",
            GEN_PATH,
            TEST_PATH,
        ]
        for path in files_to_check:
            lower_text = path.read_text(encoding="utf-8").lower()
            for banned in FORBIDDEN_IDENTIFIERS:
                self.assertNotIn(banned, lower_text, f"Forbidden identifier {banned!r} found in {path.name}")

    def test_generator_determinism_and_disjointness(self) -> None:
        gen = _load_generator_module()
        dev_a = gen.generate_cases("dev")
        dev_b = gen.generate_cases("dev")
        held_a = gen.generate_cases("heldout")
        held_b = gen.generate_cases("heldout")

        self.assertEqual(dev_a, dev_b)
        self.assertEqual(held_a, held_b)
        self.assertEqual(len(self.dev), 12)
        self.assertEqual(len(self.heldout), 12)
        self.assertEqual(self.dev, dev_a)
        self.assertEqual(self.heldout, held_a)

        # Tier counts: 4 t1, 4 t2, 4 t3 per split
        for split_name, cases in (("dev", self.dev), ("heldout", self.heldout)):
            self.assertEqual(sum(1 for c in cases if c["id"].startswith(f"{split_name}-t1-")), 4)
            self.assertEqual(sum(1 for c in cases if c["id"].startswith(f"{split_name}-t2-")), 4)
            self.assertEqual(sum(1 for c in cases if c["id"].startswith(f"{split_name}-t3-")), 4)

        # Disjoint inputs, payers, recipients, EINs, cities, domains across dev, heldout, and SKILL.md
        dev_inputs = {c["input"] for c in self.dev}
        held_inputs = {c["input"] for c in self.heldout}
        self.assertEqual(dev_inputs & held_inputs, set())

        dev_payers = {c["expected"]["payer_name"] for c in self.dev}
        held_payers = {c["expected"]["payer_name"] for c in self.heldout}
        self.assertEqual(len(dev_payers), 12)
        self.assertEqual(len(held_payers), 12)
        self.assertEqual(dev_payers & held_payers, set())

        skill_md_lower = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").lower()
        for pool in (gen.DEV_POOL, gen.HELDOUT_POOL):
            for key in ("payers", "recipients", "eins", "cities", "domains"):
                for item in pool[key]:
                    self.assertNotIn(item.lower(), skill_md_lower, f"Overlap with SKILL.md: {item!r}")

        for key in ("payers", "recipients", "eins", "cities", "domains"):
            self.assertEqual(set(gen.DEV_POOL[key]) & set(gen.HELDOUT_POOL[key]), set())

    def test_all_dev_and_heldout_golden_cases_render_and_grade_without_case(self) -> None:
        for split_name, cases in (("dev", self.dev), ("heldout", self.heldout)):
            for case in cases:
                cid = case["id"]
                payload = {"id": cid, "input": case["input"]}
                expected_str = json.dumps(case["expected"], ensure_ascii=False)

                rt_direct = run_checker(self.checker, "runtime", payload, expected_str, include_input=True)
                self.assertTrue(rt_direct.passed, f"{split_name}:{cid} runtime failed: {rt_direct.output}")

                gr_direct = run_checker(self.checker, "grade", case, expected_str)
                self.assertTrue(gr_direct.passed, f"{split_name}:{cid} grade failed: {gr_direct.output}")

                raw_flat = _expected_to_flat_raw(case["expected"])
                # Pure renderer check: omit --case completely
                rendered = run_renderer(self.renderer, raw_flat)
                self.assertTrue(rendered.passed, f"{split_name}:{cid} render failed: {rendered.output}")
                self.assertEqual(json.loads(rendered.output), case["expected"], f"{split_name}:{cid} mismatch")

                rt_rendered = run_checker(self.checker, "runtime", payload, rendered.output, include_input=True)
                self.assertTrue(rt_rendered.passed, f"{split_name}:{cid} rendered runtime failed: {rt_rendered.output}")

                gr_rendered = run_checker(self.checker, "grade", case, rendered.output)
                self.assertTrue(gr_rendered.passed, f"{split_name}:{cid} rendered grade failed: {gr_rendered.output}")

    def test_renderer_is_pure_function_of_input_only(self) -> None:
        render_src = self.renderer.read_text(encoding="utf-8")
        tree = ast.parse(render_src)

        read_calls = [
            ast.unparse(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"read_text", "read_bytes", "open"}
        ]
        self.assertEqual(len(read_calls), 1, f"Unexpected file reads in render.py: {read_calls}")
        self.assertIn("args.input", read_calls[0])
        self.assertNotIn("args.case", read_calls[0])

        dev_map = {c["id"]: c for c in self.dev}

        # Pure normalization: fences, form type variant, TY string, wrappers/label/EIN, dollar tokens (NO --case)
        case0 = dev_map["dev-t1-nec-ocr"]
        messy_raw = (
            "```json\n"
            + json.dumps(
                {
                    "form_type": "Form 1099 NEC",
                    "tax_year": "TY 2024",
                    "payer_name": "  **Payer: Ironwood Freight Systems LLC (EIN 31-4092811)**  ",
                    "box_1": "USD $2,680.08",
                    "box_2": "none",
                    "box_3": "",
                    "box_4": "422.22 USD",
                    "box_5": "$222.59",
                    "box_8": "0",
                }
            )
            + "\n```"
        )
        res0 = run_renderer(self.renderer, messy_raw)
        self.assertTrue(res0.passed, res0.output)
        self.assertEqual(json.loads(res0.output), case0["expected"])

        # Pure Unicode NFD -> NFC normalization without --case
        case8 = dev_map["dev-t2-int-unicode"]
        nfd_raw = json.dumps(
            {
                "form_type": "1099INT",
                "tax_year": 2024,
                "payer_name": "Institution: Bru\u0308cken   Regional Bancorp (Tax ID 38-1174920)",
                "box_1": "$969.61",
                "box_2": "$0.00",
                "box_3": "$77.50",
                "box_4": None,
                "box_5": "$0.56",
                "box_8": "$51.62",
            },
            ensure_ascii=False,
        )
        res8 = run_renderer(self.renderer, nfd_raw)
        self.assertTrue(res8.passed, res8.output)
        self.assertEqual(json.loads(res8.output), case8["expected"])

        # Override case: renderer takes final corrected figures from --input and ignores --case
        case4 = dev_map["dev-t2-nec-override"]
        corrected_raw = json.dumps(
            {
                "form_type": "1099-NEC",
                "tax_year": 2025,
                "payer_name": "Redstone Mechanical Corp.",
                "box_1": "$3,603.29",
                "box_2": "0.00",
                "box_3": "0.00",
                "box_4": "$303.63",
                "box_5": "0.00",
                "box_8": "0.00",
            }
        )
        res4 = run_renderer(self.renderer, corrected_raw)
        self.assertTrue(res4.passed, res4.output)
        self.assertEqual(json.loads(res4.output), case4["expected"])

        # Verify subprocess without --case and with a nonexistent --case path behave identically
        with tempfile.TemporaryDirectory(prefix="p90-pure-render-") as tmp:
            raw_file = Path(tmp) / "raw.txt"
            raw_file.write_text(corrected_raw, encoding="utf-8")

            proc_no_case = subprocess.run(
                [sys.executable, str(self.renderer), "--input", str(raw_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            proc_bogus_case = subprocess.run(
                [
                    sys.executable,
                    str(self.renderer),
                    "--input",
                    str(raw_file),
                    "--case",
                    str(Path(tmp) / "does-not-exist.json"),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_no_case.returncode, 0, proc_no_case.stderr)
            self.assertEqual(proc_bogus_case.returncode, 0, proc_bogus_case.stderr)
            self.assertEqual(proc_no_case.stdout, proc_bogus_case.stdout)

        # Passing stale pre-override values does NOT silently rewrite them from --case
        stale_raw = json.dumps(
            {
                "form_type": "1099-NEC",
                "tax_year": 2025,
                "payer_name": "Redstone Mechanical Corp.",
                "box_1": "$3,128.04",
                "box_2": "0.00",
                "box_3": "0.00",
                "box_4": "$218.13",
                "box_5": "0.00",
                "box_8": "0.00",
            }
        )
        res_stale = run_renderer(self.renderer, stale_raw, {"id": case4["id"], "input": case4["input"]})
        self.assertTrue(res_stale.passed, res_stale.output)
        self.assertNotEqual(json.loads(res_stale.output), case4["expected"])

    def test_renderer_rejects_bad_inputs(self) -> None:
        bad_non_json = run_renderer(self.renderer, "not json at all")
        self.assertFalse(bad_non_json.passed)
        self.assertIn("FIX:", bad_non_json.output)

        bad_nec_box2 = run_renderer(
            self.renderer,
            json.dumps(
                {
                    "form_type": "1099-NEC",
                    "tax_year": 2024,
                    "payer_name": "Ironwood Freight Systems LLC",
                    "box_1": "2680.08",
                    "box_2": "5000.00",
                    "box_3": "0.00",
                    "box_4": "422.22",
                    "box_5": "222.59",
                    "box_8": "0.00",
                }
            ),
        )
        self.assertFalse(bad_nec_box2.passed)
        self.assertIn("FIX:", bad_nec_box2.output)
        self.assertNotIn("set box_2 to", bad_nec_box2.output.lower())

        bad_neg = run_renderer(
            self.renderer,
            json.dumps(
                {
                    "form_type": "1099-NEC",
                    "tax_year": 2024,
                    "payer_name": "Ironwood Freight Systems LLC",
                    "box_1": "-10.00",
                    "box_2": "0.00",
                    "box_3": "0.00",
                    "box_4": "422.22",
                    "box_5": "222.59",
                    "box_8": "0.00",
                }
            ),
        )
        self.assertFalse(bad_neg.passed)
        self.assertIn("FIX:", bad_neg.output)

    def test_nec_box_3_golden_parachute_is_accepted_but_box_8_is_not(self) -> None:
        source = (
            "Form 1099-NEC | Tax Year: 2025\n"
            "PAYER: Quarrystone Fabrication Co.\n"
            "Box 1 Nonemployee compensation: $12,400.00\n"
            "Box 3 Excess golden parachute payments: $8,750.00\n"
            "Box 4 Federal income tax withheld: $1,860.00"
        )
        flat = {
            "form_type": "1099-NEC",
            "tax_year": 2025,
            "payer_name": "Quarrystone Fabrication Co.",
            "box_1": "$12,400.00",
            "box_2": "0.00",
            "box_3": "$8,750.00",
            "box_4": "$1,860.00",
            "box_5": "0.00",
            "box_8": "0.00",
        }
        rendered = run_renderer(self.renderer, json.dumps(flat))
        self.assertTrue(rendered.passed, rendered.output)
        out = json.loads(rendered.output)
        self.assertEqual([b["box"] for b in out["boxes"]], [1, 3, 4])
        self.assertEqual(out["gross_income"], 21150.0)
        case = {"id": "nec-box3", "input": source}
        runtime = run_checker(self.checker, "runtime", case, rendered.output, include_input=True)
        self.assertTrue(runtime.passed, runtime.output)

        flat_box8 = dict(flat, box_8="$8,750.00", box_3="0.00")
        bad_render = run_renderer(self.renderer, json.dumps(flat_box8))
        self.assertFalse(bad_render.passed)
        self.assertIn("box_8", bad_render.output)
        bad_out = dict(out, boxes=[{"box": 1, "amount": 12400.0}, {"box": 4, "amount": 1860.0}, {"box": 8, "amount": 8750.0}])
        bad_runtime = run_checker(self.checker, "runtime", case, json.dumps(bad_out), include_input=True)
        self.assertFalse(bad_runtime.passed)
        self.assertIn("invalid for '1099-NEC'", bad_runtime.output)

    def test_checker_rejects_runtime_and_grade_failures_without_leaking_answers(self) -> None:
        dev_map = {c["id"]: c for c in self.dev}
        case_nec = dev_map["dev-t1-nec-ocr"]
        case_int = dev_map["dev-t1-int-portal"]
        case_override = dev_map["dev-t2-nec-override"]
        rt_nec = {"id": case_nec["id"], "input": case_nec["input"]}
        rt_int = {"id": case_int["id"], "input": case_int["input"]}

        # 1. Markdown fences and non-JSON
        for bad_out in ("", "```json\n{}\n```", "Here is the JSON: {}"):
            res = run_checker(self.checker, "runtime", rt_nec, bad_out, include_input=True)
            self.assertFalse(res.passed)
            self.assertIn("FIX:", res.output)

        # 2. Wrong box_sum (off by 1 cent)
        bad_sum = dict(case_nec["expected"])
        bad_sum["box_sum"] = round(bad_sum["box_sum"] + 0.01, 2)
        res_sum = run_checker(self.checker, "runtime", rt_nec, json.dumps(bad_sum), include_input=True)
        self.assertFalse(res_sum.passed)
        self.assertIn("box_sum", res_sum.output)

        # 3. Wrong gross_income on 1099-INT (mistakenly subtracting or omitting Box 8)
        bad_gross = dict(case_int["expected"])
        bad_gross["gross_income"] = round(bad_gross["gross_income"] - 1.0, 2)
        res_gross = run_checker(self.checker, "runtime", rt_int, json.dumps(bad_gross), include_input=True)
        self.assertFalse(res_gross.passed)
        self.assertIn("gross_income", res_gross.output)

        # 4. Unsorted boxes
        bad_sort = dict(case_int["expected"])
        bad_sort["boxes"] = list(reversed(case_int["expected"]["boxes"]))
        res_sort = run_checker(self.checker, "runtime", rt_int, json.dumps(bad_sort), include_input=True)
        self.assertFalse(res_sort.passed)
        self.assertIn("sorted", res_sort.output)

        # 5. Federal withholding mismatch with Box 4
        bad_fed = dict(case_nec["expected"])
        bad_fed["federal_withholding"] = 0.0
        res_fed = run_checker(self.checker, "runtime", rt_nec, json.dumps(bad_fed), include_input=True)
        self.assertFalse(res_fed.passed)
        self.assertIn("federal_withholding", res_fed.output)

        # 6. Ungrounded payer placeholder or ungrounded dollar amount
        bad_payer = dict(case_nec["expected"])
        bad_payer["payer_name"] = "TBD"
        res_payer = run_checker(self.checker, "runtime", rt_nec, json.dumps(bad_payer), include_input=True)
        self.assertFalse(res_payer.passed)
        self.assertIn("placeholder", res_payer.output)

        bad_amt = json.loads(json.dumps(case_nec["expected"]))
        bad_amt["boxes"][0]["amount"] = 9999.99
        bad_amt["gross_income"] = 9999.99
        bad_amt["box_sum"] = round(9999.99 + 422.22 + 222.59, 2)
        res_amt = run_checker(self.checker, "runtime", rt_nec, json.dumps(bad_amt), include_input=True)
        self.assertFalse(res_amt.passed)
        self.assertIn("does not appear in the source text", res_amt.output)

        # 7. Sub-cent precision rejected
        bad_prec = json.loads(json.dumps(case_nec["expected"]))
        bad_prec["box_sum"] = 3324.891
        res_prec = run_checker(self.checker, "runtime", rt_nec, json.dumps(bad_prec), include_input=True)
        self.assertFalse(res_prec.passed)
        self.assertIn("2 decimal places", res_prec.output)

        # 8. Stale pre-override value: runtime does NOT leak override answers; grade catches it
        stale_out = {
            "form_type": "1099-NEC",
            "tax_year": 2025,
            "payer_name": "Redstone Mechanical Corp.",
            "boxes": [{"box": 1, "amount": 3128.04}, {"box": 4, "amount": 218.13}],
            "federal_withholding": 218.13,
            "gross_income": 3128.04,
            "box_sum": 3346.17,
        }
        res_stale_rt = run_checker(
            self.checker,
            "runtime",
            {"id": case_override["id"], "input": case_override["input"]},
            json.dumps(stale_out),
            include_input=True,
        )
        self.assertTrue(res_stale_rt.passed, res_stale_rt.output)
        self.assertNotIn("override", res_stale_rt.output.lower())
        res_stale_grade = run_checker(self.checker, "grade", case_override, json.dumps(stale_out))
        self.assertFalse(res_stale_grade.passed)
        self.assertIn("FAIL: boxes", res_stale_grade.output)

        # 9. Grade catches semantically wrong grounded values (tax_year or form_type) without runtime leaking them
        wrong_year_but_grounded = json.loads(json.dumps(case_override["expected"]))
        wrong_year_but_grounded["tax_year"] = 2024
        res_grade = run_checker(self.checker, "grade", case_override, json.dumps(wrong_year_but_grounded))
        self.assertFalse(res_grade.passed)
        self.assertIn("FAIL: tax_year", res_grade.output)

        wrong_form_rt = json.loads(json.dumps(case_nec["expected"]))
        wrong_form_rt["form_type"] = "1099-INT"
        res_form_rt = run_checker(self.checker, "runtime", rt_nec, json.dumps(wrong_form_rt), include_input=True)
        self.assertNotIn("change `form_type`", res_form_rt.output)
        res_form_grade = run_checker(self.checker, "grade", case_nec, json.dumps(wrong_form_rt))
        self.assertFalse(res_form_grade.passed)
        self.assertIn("FAIL: form_type", res_form_grade.output)


if __name__ == "__main__":
    unittest.main()
