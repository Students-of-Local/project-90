"""Unit tests for the branch-name-gen Project 90 skill, generator, renderer, and checker."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, load_skill, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402
from p90.training import export_training_jsonl  # noqa: E402

SKILL_ID = "branch-name-gen"
SKILL_DIR = ROOT / "skills" / SKILL_ID
RENDERER = SKILL_DIR / "scripts" / "render.py"
CHECKER = SKILL_DIR / "scripts" / "check.py"
GENERATOR_PATH = ROOT / "scripts" / "eval_generators" / f"{SKILL_ID}.py"

BANNED_IDENTIFIERS = (
    "dono" + "van",
    "ba" + "ney",
    "d" + "ba" + "ney",
    "ba" + "ney75",
    "par" + "ish1",
    "rec" + "tory1",
    "chap" + "el1",
    "mag" + "nus",
    "poly" + "carp",
    "he" + "lives",
)


def _load_generator_module():
    spec = importlib.util.spec_from_file_location("branch_name_gen_eval_gen", GENERATOR_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestWaveBranchNameGen(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gen = _load_generator_module()
        cls.dev = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        cls.heldout = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        cls.dev_by_id = {c["id"]: c for c in cls.dev}
        cls.heldout_by_id = {c["id"]: c for c in cls.heldout}

    def test_security_scan_and_schema_validation(self) -> None:
        report = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(report.passed, f"Security scan findings: {report.findings}")
        self.assertEqual(report.findings, [])

        errors = validate_skill(SKILL_ID, ROOT)
        self.assertEqual(errors, [], f"Skill validation failed: {errors}")

        spec = load_skill(SKILL_ID, ROOT)
        self.assertEqual(spec.manifest["id"], SKILL_ID)
        self.assertEqual(spec.manifest["domain"], "dev-git")
        self.assertEqual(spec.manifest["fulfills"], [SKILL_ID])
        self.assertLessEqual(spec.manifest["max_params_b"], 3.0)
        self.assertFalse(spec.manifest["think"])
        self.assertNotIn("bare_output_schema", spec.manifest)
        self.assertGreater(len(spec.manifest["bare_prompt"]), 40)

    def test_skill_md_constraints(self) -> None:
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md has {len(lines)} lines (limit 95)")
        self.assertLessEqual(len(lines), 120)
        self.assertNotIn("```", text)
        self.assertIn("name: branch-name-gen", text)
        self.assertIn("type, ticket_id, title", text)
        self.assertNotRegex(text.lower(), r"\bnever\b|\bdo not\b|\bdon't\b")

    def test_forbidden_identifiers_absent_everywhere(self) -> None:
        files_to_check = [
            SKILL_DIR / "manifest.json",
            SKILL_DIR / "SKILL.md",
            RENDERER,
            CHECKER,
            SKILL_DIR / "evals" / "dev.jsonl",
            SKILL_DIR / "evals" / "heldout.jsonl",
            GENERATOR_PATH,
            Path(__file__).resolve(),
        ]
        for path in files_to_check:
            lowered = path.read_text(encoding="utf-8").lower()
            for banned in BANNED_IDENTIFIERS:
                self.assertNotIn(banned, lowered, f"Forbidden identifier found in {path.name}")

    def test_generator_determinism_and_disjoint_pools(self) -> None:
        self.assertEqual(len(self.dev), 12)
        self.assertEqual(len(self.heldout), 12)

        dev_again = self.gen.generate_cases("dev")
        held_again = self.gen.generate_cases("heldout")
        self.assertEqual(self.dev, dev_again)
        self.assertEqual(self.heldout, held_again)
        self.assertEqual(dev_again, self.gen.generate_cases("dev"))
        self.assertEqual(held_again, self.gen.generate_cases("heldout"))

        dev_inputs = {c["input"].strip() for c in self.dev}
        held_inputs = {c["input"].strip() for c in self.heldout}
        self.assertEqual(dev_inputs & held_inputs, set())

        dev_expected = {c["expected"] for c in self.dev}
        held_expected = {c["expected"] for c in self.heldout}
        self.assertEqual(len(dev_expected), 12)
        self.assertEqual(len(held_expected), 12)
        self.assertEqual(dev_expected & held_expected, set())

        # Verify pool disjointness across DEV_POOL, HELDOUT_POOL, and SKILL.md examples
        dev_pool = self.gen.DEV_POOL
        held_pool = self.gen.HELDOUT_POOL
        for key in ("prefixes", "names", "orgs", "domains", "channels", "paths", "distractors"):
            self.assertEqual(set(dev_pool[key]) & set(held_pool[key]), set(), f"Overlap in pool {key}")

        skill_examples = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").split("## Examples", 1)[1].lower()
        for pool in (dev_pool, held_pool):
            for key in ("names", "orgs", "domains", "channels", "paths"):
                for item in pool[key]:
                    self.assertNotIn(item.lower(), skill_examples)
            for pfx in pool["prefixes"]:
                self.assertNotIn(f"{pfx.lower()}-", skill_examples)
                self.assertNotIn(f"{pfx.lower()}_", skill_examples)

        # Ensure SKILL.md reserved domain terms do not leak into dev or heldout payloads
        reserved = set(self.gen.SKILL_MD_RESERVED_TOKENS)
        for split_cases in (self.dev, self.heldout):
            for case in split_cases:
                tokens = set(re.findall(r"[a-z0-9]+", case["input"].lower()))
                self.assertEqual(tokens & reserved, set(), f"Case {case['id']} collided with SKILL.md tokens")

    def test_all_dev_and_heldout_golden_outputs_render_and_pass(self) -> None:
        git_bin = shutil.which("git")
        for split, cases in (("dev", self.dev), ("heldout", self.heldout)):
            cards_by_id = {x["id"]: x["card"] for x in self.gen.generate_golden_cards(split)}
            for case in cases:
                cid = case["id"]
                runtime_case = {"id": cid, "input": case["input"]}
                card = cards_by_id[cid]

                rendered = run_renderer(RENDERER, json.dumps(card, ensure_ascii=False), runtime_case)
                self.assertTrue(rendered.passed, f"{cid} render failed: {rendered.output}")
                self.assertEqual(rendered.output.strip(), case["expected"], f"{cid} rendered mismatch")

                rt = run_checker(CHECKER, "runtime", runtime_case, rendered.output, include_input=True)
                self.assertTrue(rt.passed, f"{cid} runtime check failed: {rt.output}")

                gr = run_checker(CHECKER, "grade", case, rendered.output)
                self.assertTrue(gr.passed, f"{cid} grade check failed: {gr.output}")

                self.assertLessEqual(len(case["expected"]), 64)
                if git_bin:
                    proc = subprocess.run(
                        [git_bin, "check-ref-format", "--branch", case["expected"]],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, f"{cid} failed git check-ref-format: {proc.stderr}")

    def test_renderer_uniform_normalization_and_validation(self) -> None:
        noisy_card = json.dumps(
            {
                "type": "Enhancement",
                "ticket_id": "  [ENG_204]  ",
                "title": "  \"[FEAT] ENG-204: **Add OAuth2 PKCE token refresh**.\"  ",
            }
        )
        res = run_renderer(RENDERER, noisy_card)
        self.assertTrue(res.passed, res.output)
        self.assertEqual(res.output.strip(), "feat/eng-204-add-oauth2-pkce-token-refresh")

        numeric_card = json.dumps(
            {
                "type": "Bug",
                "ticket_id": "Issue #147",
                "title": "[BUG] Handle empty JSON array in invoice parser.",
            }
        )
        res_num = run_renderer(RENDERER, numeric_card)
        self.assertTrue(res_num.passed, res_num.output)
        self.assertEqual(res_num.output.strip(), "fix/147-handle-empty-json-array-in-invoice-parser")

        for bad_raw in (
            "",
            "```json\n{\"type\":\"feat\",\"ticket_id\":\"ENG-1\",\"title\":\"x\"}\n```",
            "not json",
            json.dumps({"type": "feat", "ticket_id": "ENG-1"}),
            json.dumps({"type": "feat", "ticket_id": "ENG-1", "title": "x", "extra": 1}),
            json.dumps({"type": "invalid", "ticket_id": "ENG-1", "title": "x"}),
            json.dumps({"type": "feat", "ticket_id": "NODIGITS", "title": "x"}),
            json.dumps({"type": "feat", "ticket_id": "ENG-1", "title": "!!!"}),
        ):
            bad_res = run_renderer(RENDERER, bad_raw)
            self.assertFalse(bad_res.passed, f"Expected failure for {bad_raw!r}")
            self.assertIn("FIX:", bad_res.output)

    def test_checker_rejects_adversarial_and_malformed_outputs(self) -> None:
        case = self.dev_by_id["dev-t1-jira-feat"]
        rt_payload = {"id": case["id"], "input": case["input"]}

        runtime_failures = [
            ("", "empty"),
            ("```\nfeat/eng-204-add-oauth2-pkce-token-refresh\n```", "markdown code fences"),
            ("feat/eng-204-add-oauth2-pkce-token-refresh\nextra line", "single line"),
            ("git checkout -b feat/eng-204-add-oauth2-pkce-token-refresh", "git checkout"),
            ('{"type": "feat", "ticket_id": "ENG-204", "title": "x"}', "not raw JSON"),
            ("feat/eng-204-add..oauth2", "'..'"),
            ("feat/eng-204-add.lock", "'.lock'"),
            ("feat/eng-204-add@{1}", "'@{'"),
            ("feat/eng-204-add:oauth2", "forbidden git ref"),
            ("feat/ENG-204-add-oauth2", "lowercase kebab-case"),
            ("feat/eng_204-add-oauth2", "underscores"),
            ("feat/eng-204-" + "-".join(["oauth2"] * 12), "max 64"),
            ("feat/add-oauth2-pkce-token-refresh", "exact ticket ID"),
            ("feat/eng-999-add-oauth2-pkce-token-refresh", "exact ticket ID"),
            ("feat/204-add-oauth2-pkce-token-refresh", "exact ticket ID"),
            ("feat/eng-204-implement-pkce-rotation", "do not appear in the ticket text"),
            ("feat/eng-204-todo", "placeholder"),
        ]
        for bad_out, expected_snippet in runtime_failures:
            res = run_checker(CHECKER, "runtime", rt_payload, bad_out, include_input=True)
            self.assertFalse(res.passed, f"Runtime unexpectedly accepted {bad_out!r}")
            self.assertIn("FIX:", res.output)
            self.assertIn(expected_snippet, res.output)

        # Grounded wrong semantic choice passes runtime (no ground-truth leak) but fails grade
        override_case = self.dev_by_id["dev-t2-override-all"]
        stale_branch = "feat/pay-112-add-batching-buffer"
        rt_stale = run_checker(
            CHECKER,
            "runtime",
            {"id": override_case["id"], "input": override_case["input"]},
            stale_branch,
            include_input=True,
        )
        self.assertTrue(rt_stale.passed, rt_stale.output)

        gr_stale = run_checker(CHECKER, "grade", override_case, stale_branch)
        self.assertFalse(gr_stale.passed)
        self.assertIn("FAIL:", gr_stale.output)

    def test_training_export_dev_only_and_cli_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_jsonl = tmp_dir / "train.jsonl"
            summary = export_training_jsonl([SKILL_ID], out_jsonl, root=ROOT)
            self.assertEqual(summary["records_total"], 12)
            self.assertEqual(summary["sft_ready_count"], 12)
            self.assertEqual(summary["rlvr_only_count"], 0)
            self.assertTrue(summary["heldout_excluded"])

            case = self.dev_by_id["dev-t1-jira-feat"]
            case_file = tmp_dir / "case.json"
            raw_file = tmp_dir / "raw.txt"
            out_file = tmp_dir / "out.txt"
            case_file.write_text(json.dumps({"id": case["id"], "input": case["input"]}), encoding="utf-8")
            raw_file.write_text(
                json.dumps({"type": "feat", "ticket_id": "ENG_204", "title": "Add OAuth2 PKCE token refresh"}),
                encoding="utf-8",
            )
            r_proc = subprocess.run(
                [sys.executable, str(RENDERER), "--input", str(raw_file), "--case", str(case_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_proc.returncode, 0, r_proc.stderr)
            self.assertEqual(r_proc.stdout.strip(), case["expected"])

            out_file.write_text(r_proc.stdout, encoding="utf-8")
            c_proc = subprocess.run(
                [sys.executable, str(CHECKER), "runtime", "--case", str(case_file), "--output", str(out_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(c_proc.returncode, 0, c_proc.stdout)


if __name__ == "__main__":
    unittest.main()
