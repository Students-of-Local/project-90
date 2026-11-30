"""Unit tests for the crm-lead-qualify Project 90 skill, generator, renderer, and checker."""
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
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, resolve_bare_output_schema, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "crm-lead-qualify"
SKILL_DIR = ROOT / "skills" / SKILL_ID
GENERATOR_PATH = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"

# Constructed via concatenation so no forbidden substring appears literally in this test module.
FORBIDDEN_TERMS = (
    "do" + "novan",
    "ba" + "ney",
    "d" + "ba" + "ney",
    "ba" + "ney75",
    "pa" + "rish1",
    "rec" + "tory1",
    "cha" + "pel1",
    "mag" + "nus",
    "poly" + "carp",
    "he" + "lives",
)

SKILL_EXAMPLE_ENTITIES = {
    "priya nair",
    "kestrel ops inc.",
    "p.nair@kestrelops.example",
    "+14155550101",
    "tomasz kowalski",
    "nordic millwork",
    "old mill works",
    "tomasz@oldmill.example",
    "tomasz@nordicmill.example",
    "alex finch",
    "a.finch@internal.example",
    "rival depot",
    "elena morales",
    "bayside grid corp.",
    "emorales@baysidegrid.example",
    "+16175550109",
}


def _load_generator() -> Any:
    spec = importlib.util.spec_from_file_location("crm_lead_qualify_gen", GENERATOR_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_renderer_module() -> Any:
    spec = importlib.util.spec_from_file_location("crm_lead_qualify_render", RENDERER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _reverse_raw_extraction(case: dict[str, Any], render_mod: Any) -> dict[str, str]:
    """Build a realistic messy LFM3 intermediate JSON payload matching the case semantics."""
    exp = case["expected"]
    inp = str(case["input"])
    tier = exp["company_size_tier"]

    raw_hc = ""
    if tier != "unknown":
        candidates: list[str] = []
        for pat in (
            r"(?:Company Size|Team Headcount|EMPLOYEES|Company Headcount|Employees|Staff Count|Headcount|Team Size)\*{0,2}\s*(?::|=|->|to)\s*([^\n.,;]+)",
            r"\b(\d[\d,]*(?:\.\d+)?\s*k?(?:\s*(?:-|to|–|—)\s*\d[\d,]*(?:\.\d+)?\s*k?)?\+?\s*(?:employees?|staff|people|ftes?|headcount))\b",
            r"\b(solo(?:\s+founder)?|just me|sole proprietor|freelancer|self-employed)\b",
        ):
            for m in re.finditer(pat, inp, re.I):
                candidates.append(m.group(1).strip().rstrip(".,;"))
        for cand in reversed(candidates):
            parsed_tier, fixes = render_mod._parse_headcount_tier(cand)
            if not fixes and parsed_tier == tier:
                raw_hc = cand
                break
        if not raw_hc:
            raw_hc = {
                "startup": "18 employees",
                "smb": "120 employees",
                "mid_market": "450 staff",
                "enterprise": "1.5k employees",
            }[tier]

    raw_phone = ""
    if exp["phone"] is not None:
        raw_phone = exp["phone"]
        phone_candidates: list[str] = []
        for m in re.finditer(
            r"(?:\+|00)?[\d\s().-]{7,24}(?:\s*(?:,|;)?\s*(?:ext\.?|extension|x|#)\s*[:.=]?\s*\d+)?",
            inp,
            re.I,
        ):
            phone_candidates.append(m.group(0).strip())
        for cand in reversed(phone_candidates):
            norm_p, p_fixes = render_mod._normalize_phone(cand)
            if not p_fixes and norm_p == exp["phone"]:
                raw_phone = cand
                break

    return {
        "contact_name": exp["contact_name"],
        "email": exp["email"].upper(),
        "phone": raw_phone,
        "company": exp["company"],
        "employee_count_text": raw_hc,
        "intent_category": exp["intent_category"],
    }


class TestCrmLeadQualifySkill(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gen = _load_generator()
        cls.render_mod = _load_renderer_module()
        cls.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        cls.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")

    def test_security_scan_and_schema_validation_pass(self) -> None:
        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Security scan failed: {rep.findings}")
        self.assertEqual(rep.findings, [])

        errs = validate_skill(SKILL_ID, ROOT)
        self.assertEqual(errs, [], f"validate_skill returned errors: {errs}")

        spec = load_skill(SKILL_ID, ROOT)
        m = spec.manifest
        self.assertEqual(m["id"], SKILL_ID)
        self.assertEqual(m["domain"], "business-ops")
        self.assertEqual(m["think"], False)
        self.assertGreater(len(m["bare_prompt"]), 40)
        self.assertIsNotNone(resolve_bare_output_schema(m))
        self.assertNotEqual(m["output_schema"], m["bare_output_schema"])
        # Ensure no minLength inside anyOf schemas
        bare_phone = m["bare_output_schema"]["properties"]["phone"]
        for item in bare_phone.get("anyOf", []):
            self.assertNotIn("minLength", item)

    def test_skill_md_budget_and_positive_rules(self) -> None:
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md has {len(lines)} lines (max 95)")
        self.assertNotIn("```", text)
        self.assertIsNone(re.search(r"\b(?:never|do not|don't|avoid|cannot|can't)\b", text, re.I))

    def test_no_forbidden_identifiers_anywhere(self) -> None:
        targets = [
            SKILL_DIR / "manifest.json",
            SKILL_DIR / "SKILL.md",
            RENDERER,
            CHECKER,
            SKILL_DIR / "evals" / "dev.jsonl",
            SKILL_DIR / "evals" / "heldout.jsonl",
            GENERATOR_PATH,
            Path(__file__),
        ]
        for path in targets:
            low = path.read_text(encoding="utf-8").lower()
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, low, f"Forbidden term detected in {path.name}")

    def test_renderer_is_pure_function_of_input_only(self) -> None:
        source = RENDERER.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(RENDERER))

        # Verify render.py never indexes ["input"], never calls .get("input"), and only reads args.input
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                self.assertNotEqual(node.slice.value, "input", "render.py must never read case['input']")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "get" and node.args and isinstance(node.args[0], ast.Constant):
                    self.assertNotEqual(node.args[0].value, "input", "render.py must never call .get('input')")
                if node.func.attr == "read_text":
                    # Only Path(args.input).read_text(...) is allowed
                    self.assertIsInstance(node.func.value, ast.Call)
                    self.assertTrue(node.func.value.args)
                    arg0 = node.func.value.args[0]
                    self.assertIsInstance(arg0, ast.Attribute)
                    self.assertEqual(arg0.attr, "input")

        # Verify --case is accepted by CLI but strictly ignored (even pointing to a non-existent path)
        adv_case = next(c for c in self.dev if c["id"] == "dev-adversarial-01")
        stale_extract = json.dumps(
            {
                "contact_name": "Rafael Castillo, Jr.",
                "email": "r.castillo@oldbridgepaper.com",
                "phone": "(404) 555-0113",
                "company": "Oldbridge Paper",
                "employee_count_text": "35",
                "intent_category": "demo_request",
            }
        )
        with tempfile.TemporaryDirectory(prefix="p90-pure-render-") as tmp:
            tmp_path = Path(tmp)
            in_file = tmp_path / "llm_out.json"
            in_file.write_text(stale_extract, encoding="utf-8")
            case_file = tmp_path / "case.json"
            case_file.write_text(json.dumps({"id": adv_case["id"], "input": adv_case["input"]}), encoding="utf-8")

            p_no_case = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(in_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            p_with_case = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(in_file), "--case", str(case_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            p_missing_case = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(in_file), "--case", str(tmp_path / "missing.json")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_no_case.returncode, 0, p_no_case.stderr)
            self.assertEqual(p_no_case.stdout, p_with_case.stdout)
            self.assertEqual(p_no_case.stdout, p_missing_case.stdout)
            rendered_obj = json.loads(p_no_case.stdout)
            # Must reflect ONLY --input, never overrides from case["input"]
            self.assertEqual(rendered_obj["email"], "r.castillo@oldbridgepaper.com")
            self.assertEqual(rendered_obj["company"], "Oldbridge Paper")
            self.assertEqual(rendered_obj["company_size_tier"], "startup")

    def test_generator_determinism_and_split_disjointness(self) -> None:
        self.assertEqual(len(self.dev), 12)
        self.assertEqual(len(self.heldout), 12)
        self.assertEqual(self.gen.generate_cases("dev"), self.dev)
        self.assertEqual(self.gen.generate_cases("heldout"), self.heldout)

        # Tier counts in each split (4 realistic, 4 adversarial, 4 stress)
        for split_name, rows in (("dev", self.dev), ("heldout", self.heldout)):
            ids = [r["id"] for r in rows]
            self.assertEqual(sum(1 for i in ids if "-realistic-" in i), 4, split_name)
            self.assertEqual(sum(1 for i in ids if "-adversarial-" in i), 4, split_name)
            self.assertEqual(sum(1 for i in ids if "-stress-" in i), 4, split_name)

        dev_inputs = {r["input"].strip() for r in self.dev}
        held_inputs = {r["input"].strip() for r in self.heldout}
        self.assertEqual(dev_inputs & held_inputs, set())

        def _entities(rows: list[dict[str, Any]]) -> set[str]:
            ents: set[str] = set()
            for r in rows:
                e = r["expected"]
                ents.add(e["contact_name"].lower())
                ents.add(e["email"].lower())
                ents.add(e["company"].lower())
                if e["phone"]:
                    ents.add(e["phone"])
                ents.add(e["email"].split("@", 1)[1].lower())
            return ents

        dev_ents = _entities(self.dev)
        held_ents = _entities(self.heldout)
        self.assertEqual(dev_ents & held_ents, set())
        self.assertEqual(dev_ents & SKILL_EXAMPLE_ENTITIES, set())
        self.assertEqual(held_ents & SKILL_EXAMPLE_ENTITIES, set())

        # Verify all 5 tiers, 5 intents, and 6 routing owners are covered in both splits
        for rows in (self.dev, self.heldout):
            tiers = {r["expected"]["company_size_tier"] for r in rows}
            intents = {r["expected"]["intent_category"] for r in rows}
            owners = {r["expected"]["routing_owner"] for r in rows}
            self.assertEqual(tiers, {"startup", "smb", "mid_market", "enterprise", "unknown"})
            self.assertEqual(
                intents,
                {"demo_request", "pricing_quote", "support_existing", "partnership", "general_inquiry"},
            )
            self.assertEqual(
                owners,
                {"enterprise-ae", "mid-market-ae", "smb-ae", "inbound-sdr", "partner-team", "support-team"},
            )

    def test_all_dev_and_heldout_golden_and_rendered_outputs_pass_without_case(self) -> None:
        for split_rows in (self.dev, self.heldout):
            for case in split_rows:
                runtime_payload = {"id": case["id"], "input": case["input"]}
                golden = json.dumps(case["expected"], ensure_ascii=False)

                rt_res = run_checker(CHECKER, "runtime", runtime_payload, golden, include_input=True)
                self.assertTrue(rt_res.passed, f"{case['id']} runtime failed: {rt_res.output}")

                gr_res = run_checker(CHECKER, "grade", case, golden)
                self.assertTrue(gr_res.passed, f"{case['id']} grade failed: {gr_res.output}")

                raw_extract = json.dumps(_reverse_raw_extraction(case, self.render_mod), ensure_ascii=False)
                # Omit --case completely (runtime_payload=None) to prove pure rendering
                rend_res = run_renderer(RENDERER, raw_extract)
                self.assertTrue(rend_res.passed, f"{case['id']} render failed: {rend_res.output}")
                self.assertEqual(json.loads(rend_res.output), case["expected"], case["id"])

                # Also verify direct pure function render_lead_json matches
                fn_out, fn_fixes = self.render_mod.render_lead_json(raw_extract)
                self.assertEqual(fn_fixes, [], case["id"])
                assert fn_out is not None
                self.assertEqual(json.loads(fn_out), case["expected"], case["id"])

                rend_rt = run_checker(CHECKER, "runtime", runtime_payload, rend_res.output, include_input=True)
                self.assertTrue(rend_rt.passed, rend_rt.output)
                rend_gr = run_checker(CHECKER, "grade", case, rend_res.output)
                self.assertTrue(rend_gr.passed, rend_gr.output)

    def test_renderer_normalizes_wrappers_casing_unicode_and_headcount_without_case(self) -> None:
        messy = json.dumps(
            {
                "contact_name": '  "Dr. Priya Nair, MBA, Ph.D."  ',
                "email": "mailto:P.NAIR@KESTRELOPS.EXAMPLE",
                "phone": "(415) 555-0101 ext. 88",
                "company": "  **kestrel ops inc.**  ",
                "employee_count_text": "50-220 employees",
                "intent_category": "pricing_quote",
            }
        )
        res = run_renderer(RENDERER, messy)
        self.assertTrue(res.passed, res.output)
        self.assertEqual(
            json.loads(res.output),
            {
                "contact_name": "Priya Nair",
                "email": "p.nair@kestrelops.example",
                "phone": "+14155550101",
                "company": "Kestrel Ops Inc.",
                "company_size_tier": "smb",
                "intent_category": "pricing_quote",
                "routing_owner": "smb-ae",
            },
        )

        # Comma-flipped name + international trunk (0) + parenthesized headcount
        intl_messy = json.dumps(
            {
                "contact_name": "Dr. McAllister, Owen, CPA",
                "email": "<O.MCALLISTER@SILVERLINETEXTILES.COM>",
                "phone": "+44 (0) 20 7946 0118 ext. 305",
                "company": "Silverline Textiles (1.25k employees)",
                "employee_count_text": "1.25k employees",
                "intent_category": "support_existing",
            }
        )
        intl_res = run_renderer(RENDERER, intl_messy)
        self.assertTrue(intl_res.passed, intl_res.output)
        self.assertEqual(
            json.loads(intl_res.output),
            {
                "contact_name": "Owen McAllister",
                "email": "o.mcallister@silverlinetextiles.com",
                "phone": "+442079460118",
                "company": "Silverline Textiles",
                "company_size_tier": "enterprise",
                "intent_category": "support_existing",
                "routing_owner": "support-team",
            },
        )

        # NFD decomposed Unicode normalization + parenthesized headcount on dev-adversarial-03
        uni_case = next(c for c in self.dev if c["id"] == "dev-adversarial-03")
        nfd_extract = json.dumps(
            {
                "contact_name": "Dr. Sofi\u0301a A\u0301lvarez-Me\u0301ndez, Ph.D.",
                "email": "S.ALVAREZ.MENDEZ@SUMMITRAIL.IO",
                "phone": "N/A",
                "company": "Summit Rail Systems",
                "employee_count_text": "(49 employees)",
                "intent_category": "pricing_quote",
            },
            ensure_ascii=False,
        )
        uni_res = run_renderer(RENDERER, nfd_extract)
        self.assertTrue(uni_res.passed, uni_res.output)
        self.assertEqual(json.loads(uni_res.output), uni_case["expected"])

    def test_renderer_keeps_short_surnames_and_honors_exclusive_headcount_bounds(self) -> None:
        def render(name: str, headcount: str) -> dict:
            raw = json.dumps(
                {
                    "contact_name": name,
                    "email": "lead@tallowgrid.example",
                    "phone": "(415) 555-0101",
                    "company": "Tallowgrid Labs",
                    "employee_count_text": headcount,
                    "intent_category": "pricing_quote",
                }
            )
            res = run_renderer(RENDERER, raw)
            self.assertTrue(res.passed, res.output)
            return json.loads(res.output)

        names = {
            "Minh Do": "Minh Do",
            "Do, Minh": "Minh Do",
            "Naoko Ii": "Naoko Ii",
            "Lisa Pe": "Lisa Pe",
            "Hon Wai Chan": "Hon Wai Chan",
            "Hon. Lee Smith": "Lee Smith",
            "John Smith II": "John Smith",
            "Jane Smith, MD": "Jane Smith",
            "Jane Smith M.D.": "Jane Smith",
            "MINH VAN DO": "Minh Van Do",
            "NGUYEN THI DO": "Nguyen Thi Do",
            "DO, MINH VAN": "Minh Van Do",
            "PROF. AMINA OKAFOR MD": "Amina Okafor",
            "JOHN SMITH II": "John Smith",
        }
        for raw_name, want in names.items():
            self.assertEqual(render(raw_name, "45")["contact_name"], want, raw_name)

        tiers = {
            "under 50": "startup",
            "<50": "startup",
            "below 50": "startup",
            "less than 250": "smb",
            "fewer than 1k": "mid_market",
            "50": "smb",
            "up to 50": "smb",
            "team of under 50": "startup",
            "staff under 250": "smb",
            "more than 49": "smb",
            "over 249": "mid_market",
            "greater than 999": "enterprise",
            ">=50": "smb",
            "50+": "smb",
        }
        for raw_count, want in tiers.items():
            self.assertEqual(render("Minh Do", raw_count)["company_size_tier"], want, raw_count)

        lead = "Name: Minh Do\nEmail: lead@tallowgrid.example\nPhone: (415) 555-0101\nCompany: Tallowgrid Labs\nTeam: 45"
        out = json.dumps(render("Minh Do", "45"))
        rt = run_checker(CHECKER, "runtime", {"id": "x", "input": lead}, out, include_input=True)
        self.assertNotIn("post-nominal", rt.output)
        self.assertNotIn("honorific", rt.output)

    def test_renderer_rejects_malformed_inputs_without_case(self) -> None:
        for bad_raw in (
            "",
            "```json\n{}\n```",
            "not json",
            json.dumps({"contact_name": "Marcus Vance"}),
            json.dumps(
                {
                    "contact_name": "Marcus Vance",
                    "email": "not-an-email",
                    "phone": "",
                    "company": "Verdant Freight LLC",
                    "employee_count_text": "120",
                    "intent_category": "demo_request",
                }
            ),
            json.dumps(
                {
                    "contact_name": "Marcus Vance",
                    "email": "m.vance@verdantfreight.com",
                    "phone": "12345",
                    "company": "Verdant Freight LLC",
                    "employee_count_text": "120",
                    "intent_category": "demo_request",
                }
            ),
            json.dumps(
                {
                    "contact_name": "Marcus Vance",
                    "email": "m.vance@verdantfreight.com",
                    "phone": "",
                    "company": "Verdant Freight LLC",
                    "employee_count_text": "many people",
                    "intent_category": "demo_request",
                }
            ),
            json.dumps(
                {
                    "contact_name": "Marcus Vance",
                    "email": "m.vance@verdantfreight.com",
                    "phone": "",
                    "company": "Verdant Freight LLC",
                    "employee_count_text": "120",
                    "intent_category": "urgent_escalation",
                }
            ),
        ):
            r = run_renderer(RENDERER, bad_raw)
            self.assertFalse(r.passed, f"Expected renderer failure for {bad_raw!r}")
            self.assertIn("FIX:", r.output)
            self.assertNotIn("apply override", r.output.lower())

    def test_checker_rejects_runtime_and_grade_failures_without_leaking_answers(self) -> None:
        case = self.dev[0]
        rt = {"id": case["id"], "input": case["input"]}
        base = dict(case["expected"])

        # Runtime format / fence / missing key / unnormalized / routing mismatch / ungrounded / secret
        bad_runtime_outputs = [
            "",
            "```json\n" + json.dumps(base) + "\n```",
            "Here is the record:\n" + json.dumps(base),
            json.dumps({k: v for k, v in base.items() if k != "routing_owner"}),
            json.dumps({**base, "contact_name": "Mr. Marcus Vance"}),
            json.dumps({**base, "contact_name": "Marcus Vance, MBA"}),
            json.dumps({**base, "contact_name": "Ungrounded Stranger"}),
            json.dumps({**base, "email": "M.VANCE@VERDANTFREIGHT.COM"}),
            json.dumps({**base, "email": "hacker@ungrounded.org"}),
            json.dumps({**base, "phone": "(206) 555-0110"}),
            json.dumps({**base, "phone": "+19995550199"}),
            json.dumps({**base, "company": "Phantom Systems Inc."}),
            json.dumps({**base, "company_size_tier": "huge"}),
            json.dumps({**base, "routing_owner": "enterprise-ae"}),
            json.dumps({**base, "company": "sk-1234567890abcdef1234"}),
        ]
        for bad_out in bad_runtime_outputs:
            r = run_checker(CHECKER, "runtime", rt, bad_out, include_input=True)
            self.assertFalse(r.passed, f"Expected runtime failure for {bad_out!r}")
            self.assertIn("FIX:", r.output)
            # Layer 1 FIX feedback must never leak expected routing owner or expected values
            self.assertNotIn(base["routing_owner"], r.output)
            self.assertNotIn(base["email"], r.output)

        # Grade failures when runtime is internally valid but semantically wrong
        wrong_tier_consistent_owner = {**base, "company_size_tier": "enterprise", "routing_owner": "enterprise-ae"}
        rt_ok = run_checker(CHECKER, "runtime", rt, json.dumps(wrong_tier_consistent_owner), include_input=True)
        self.assertTrue(rt_ok.passed, rt_ok.output)
        gr_fail = run_checker(CHECKER, "grade", case, json.dumps(wrong_tier_consistent_owner))
        self.assertFalse(gr_fail.passed)
        self.assertIn("FAIL:", gr_fail.output)

        wrong_phone_null = {**base, "phone": None}
        gr_fail2 = run_checker(CHECKER, "grade", case, json.dumps(wrong_phone_null))
        self.assertFalse(gr_fail2.passed)
        self.assertIn("FAIL: phone=", gr_fail2.output)


if __name__ == "__main__":
    unittest.main()
