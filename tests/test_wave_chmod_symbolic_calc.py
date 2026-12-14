"""Unit tests for the chmod-symbolic-calc Project 90 skill: generator, renderer, checker."""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_ID = "chmod-symbolic-calc"
SKILL_DIR = ROOT / "skills" / SKILL_ID
GENERATOR_PATH = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"


def _load_generator() -> Any:
    spec = importlib.util.spec_from_file_location("chmod_gen", GENERATOR_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _card_from_input(case: dict[str, Any]) -> str:
    import re

    base = re.search(r"Base\s*:\s*([0-7]{3})", case["input"]).group(1)
    rules = re.search(r"Rules\s*:\s*(.+)", case["input"]).group(1).strip()
    return json.dumps({"base": base, "rules": rules})


class TestWaveChmodSymbolicCalc(unittest.TestCase):
    def setUp(self) -> None:
        self.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")

    def test_security_scan_and_schema_validation_pass(self) -> None:
        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Strict security scan failed: {rep.findings}")
        self.assertEqual(rep.findings, [], f"Expected 0 security findings, got {rep.findings}")
        self.assertEqual(validate_skill(SKILL_ID, ROOT), [], "Skill validation failed")

    def test_manifest_and_skill_md_constraints(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], SKILL_ID)
        self.assertEqual(manifest["domain"], "devops-sysadmin")
        self.assertEqual(manifest["fulfills"], [SKILL_ID])
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertIs(manifest["think"], False)
        self.assertGreater(len(manifest["bare_prompt"]), 40)

        oschema = manifest["output_schema"]
        self.assertEqual(oschema["type"], "object")
        self.assertFalse(oschema["additionalProperties"])
        self.assertEqual(oschema["required"], ["base", "rules"])

        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(skill_text.splitlines()), 120)
        self.assertNotIn("```", skill_text)
        self.assertIn("name: chmod-symbolic-calc", skill_text)

    def test_generator_determinism_and_disjoint_pools(self) -> None:
        gen = _load_generator()
        self.assertEqual(gen.generate_cases("dev"), gen.generate_cases("dev"))
        self.assertEqual(gen.generate_cases("heldout"), gen.generate_cases("heldout"))
        self.assertEqual(len(self.dev), 12)
        self.assertEqual(len(self.heldout), 12)
        self.assertEqual(self.dev, gen.generate_cases("dev"))
        self.assertEqual(self.heldout, gen.generate_cases("heldout"))

        for split_rows in (self.dev, self.heldout):
            tiers = [r["tier"] for r in split_rows]
            self.assertEqual(tiers.count("realistic"), 4)
            self.assertEqual(tiers.count("adversarial"), 4)
            self.assertEqual(tiers.count("stress"), 4)

        dev_inputs = {c["input"].strip() for c in self.dev}
        held_inputs = {c["input"].strip() for c in self.heldout}
        self.assertEqual(dev_inputs & held_inputs, set(), "dev/heldout inputs must be disjoint")

    def test_golden_outputs_render_and_pass_runtime_and_grade(self) -> None:
        for cases in (self.dev, self.heldout):
            for case in cases:
                card = _card_from_input(case)
                r_res = run_renderer(RENDERER, card)
                self.assertTrue(r_res.passed, f"{case['id']} renderer failed: {r_res.output}")
                self.assertEqual(r_res.output, case["expected"], f"{case['id']} rendered mismatch")

                rt = run_checker(CHECKER, "runtime", {"id": case["id"], "input": case["input"]}, r_res.output)
                self.assertTrue(rt.passed, f"{case['id']} runtime failed: {rt.output}")
                gr = run_checker(CHECKER, "grade", case, r_res.output)
                self.assertTrue(gr.passed, f"{case['id']} grade failed: {gr.output}")

    def test_renderer_rejects_malformed_cards(self) -> None:
        bad_cards = [
            "",
            "```json\n{\"base\": \"644\", \"rules\": \"u+x\"}\n```",
            "not json",
            json.dumps({"base": "644"}),                     # missing rules
            json.dumps({"base": "999", "rules": "u+x"}),     # non-octal base
            json.dumps({"base": "644", "rules": "q+z"}),     # invalid who/perm
            json.dumps({"base": "644", "rules": "u+x", "extra": 1}),  # additionalProperties
        ]
        for card in bad_cards:
            res = run_renderer(RENDERER, card)
            self.assertFalse(res.passed, f"renderer should reject {card!r}")
            self.assertIn("FIX:", res.output)

    def test_checker_rejects_wrong_and_malformed_outputs(self) -> None:
        case = self.dev[0]  # Base 644 u+x -> 744 rwxr--r--
        rt_payload = {"id": case["id"], "input": case["input"]}

        # Runtime check is strictly case-blind: rejects syntax errors, fences, and octal/rwx mismatches,
        # never recomputing or leaking ground truth (`744 rwxr--r--`).
        malformed_outputs = [
            "",
            "```text\n744 rwxr--r--\n```",
            "no permissions here",
            "754 rwxr-xr-x",       # octal/rwx disagree
        ]
        for out in malformed_outputs:
            res = run_checker(CHECKER, "runtime", rt_payload, out)
            self.assertFalse(res.passed, f"runtime should reject {out!r}: {res.output}")
            self.assertIn("FIX:", res.output)
            self.assertNotIn("744", res.output)

        # Well-formed but wrong answers pass case-blind runtime check and fail grade without leaking target.
        for wrong in ("644 rw-r--r--", "777 rwxrwxrwx", "000 ---------", "755 rwxr-xr-x"):
            rt = run_checker(CHECKER, "runtime", rt_payload, wrong)
            self.assertTrue(rt.passed, f"case-blind runtime should accept well-formed {wrong!r}: {rt.output}")
            gr = run_checker(CHECKER, "grade", case, wrong)
            self.assertFalse(gr.passed, f"grade should reject {wrong!r}")

        # Right octal with a wrong or missing rwx (and the reverse) must fail both phases.
        for partial in ("744 rw-r--r--", "744 ---------", "744 rwxr--r-x", "744", "rwxr--r--"):
            rt = run_checker(CHECKER, "runtime", rt_payload, partial)
            self.assertFalse(rt.passed, f"runtime should reject {partial!r}")
            self.assertIn("FIX:", rt.output)
            self.assertFalse(run_checker(CHECKER, "grade", case, partial).passed, f"grade should reject {partial!r}")

        # Grade must fail closed when the case's rules cannot be parsed.
        unparseable = {"id": "x", "input": "Base: 644", "expected": ""}
        self.assertFalse(run_checker(CHECKER, "grade", unparseable, "644 rw-r--r--").passed)


    def test_grade_requires_the_exact_single_line(self) -> None:
        case = self.dev[0]
        good = case["expected"]
        self.assertTrue(run_checker(CHECKER, "grade", case, good).passed)
        for bad in (f"{good} done.", f"{good}\nTODO", " ".join(reversed(good.split())), f"Answer: {good}"):
            result = run_checker(CHECKER, "grade", case, bad)
            self.assertFalse(result.passed, f"grade should reject {bad!r}")
            self.assertIn("exactly", result.output)


if __name__ == "__main__":
    unittest.main()
