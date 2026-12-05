"""Tests for dev_eval FAIL: diagnostics, bare file-map reply parsing, and facts_schema boilerplate repair."""
from __future__ import annotations

import json
import unittest

from p90.factory.author import (
    PROMPTS,
    Author,
    fix_lines,
    fix_rows,
    parse_reply,
    repair_facts_schema,
    runtime_lines,
)
from p90.factory.generate import facts_schema_problem
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness


class DevEvalFailLinesTest(unittest.TestCase):
    DEV = {
        "d-1": {"id": "d-1", "input": "variance 8", "expected": {"schedule_variance_days": 8}},
    }

    def test_fix_lines_keeps_grade_fail_lines_and_matches_validation_counts(self) -> None:
        dev_trial = {
            "case_id": "d-1", "seed": 1, "final_output": '{"schedule_variance_days": -8}',
            "grade_log": "FAIL: schedule_variance_days expected 8 got -8.",
        }
        val_trial = {
            "case_id": "v-1", "seed": 1, "final_output": '{"schedule_variance_days": -3}',
            "grade_log": "FAIL: schedule_variance_days expected 3 got -3.",
        }
        self.assertEqual(fix_lines(dev_trial), ["FAIL: schedule_variance_days expected 8 got -8."])
        text = fix_rows([dev_trial, val_trial], self.DEV)
        self.assertIn(
            "checker: FAIL: schedule_variance_days expected 8 got -8. (validation cases failing on this line: 1)",
            text,
        )
        self.assertNotIn("validation: 1 other failures", text)
        self.assertNotIn("got -3", text)  # validation values stay masked

    def test_fix_lines_still_ignores_non_diagnostic_crash_lines(self) -> None:
        self.assertEqual(fix_lines({"grade_log": "Traceback\ncrash"}), [])


class BareFileMapParseReplyTest(unittest.TestCase):
    def test_accepts_bare_allowed_file_map_when_files_wrapper_is_omitted(self) -> None:
        allowed = {"skills/s1345/SKILL.md", "skills/s1345/scripts/render.py", "skills/s1345/manifest.json"}
        payload = {"skills/s1345/SKILL.md": "# Skill\n", "skills/s1345/scripts/render.py": "print(1)\n"}
        text = 'Here is the updated skill:\n{"note": "ignored"}\n' + json.dumps(payload)
        self.assertEqual(parse_reply(text, allowed=allowed), payload)
        # Without `allowed`, bare maps are still refused.
        with self.assertRaisesRegex(QueueError, "reply not parseable"):
            parse_reply(text)

    def test_refuses_bare_map_with_unlisted_key_or_explicit_empty_files(self) -> None:
        allowed = {"skills/s1345/SKILL.md"}
        with self.assertRaisesRegex(QueueError, "reply not parseable"):
            parse_reply(json.dumps({"skills/s1345/SKILL.md": "ok", "evil.py": "no"}), allowed=allowed)
        with self.assertRaisesRegex(QueueError, "reply not parseable"):
            parse_reply(json.dumps({"skills/s1345/SKILL.md": "ok"}) + "\n" + json.dumps({"files": {}}), allowed=allowed)


class RepairFactsSchemaTest(unittest.TestCase):
    def test_fills_omitted_additional_properties_and_required_recursively(self) -> None:
        manifest = {
            "facts_schema": {
                "type": "object",
                "properties": {
                    "site": {"type": "string", "description": "site name"},
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "qty": {"type": "integer", "description": "quantity"},
                            },
                        },
                    },
                },
            }
        }
        self.assertEqual(facts_schema_problem(manifest["facts_schema"], ["1"]), "facts_schema")
        repaired = repair_facts_schema(manifest)
        self.assertIsNone(facts_schema_problem(repaired["facts_schema"], ["1"]))
        # Explicit additionalProperties: true is never silently overridden.
        explicit_open = {
            "facts_schema": {
                "type": "object", "additionalProperties": True,
                "properties": {"site": {"type": "string"}},
            }
        }
        self.assertEqual(facts_schema_problem(repair_facts_schema(explicit_open)["facts_schema"], ["1"]), "facts_schema")


class FixRowsRuntimeAndDedupTest(unittest.TestCase):
    DEV = {f"d-{k}": {"id": f"d-{k}", "input": f"in {k}", "expected": {"n": k}} for k in range(15)}

    def test_surfaces_runtime_log_when_renderer_rejected_raw_reply_and_never_leaks_validation(self) -> None:
        dev_render_fail = {
            "case_id": "d-0", "seed": 1, "runtime_passed": False,
            "runtime_log": 'FIX: "items" must be a non-empty list with one entry per file.',
            "grade_log": "FIX: Missing keys: archived_count.\nFIX: Remove unknown keys: purge_before.",
            "final_output": '{"studio": "Juniper Works", "purge_before": "2021-10-27", "items": []}',
        }
        dev_same_log = {
            "case_id": "d-1", "seed": 1, "runtime_passed": False,
            "runtime_log": "FIX: studio must be copied exactly.",
            "grade_log": "FIX: studio must be copied exactly.\nFAIL: studio mismatch.",
            "final_output": '{"studio": "Wrong"}',
        }
        val_render_fail = {
            "case_id": "v-0", "seed": 1, "runtime_passed": False,
            "runtime_log": "FIX: secret validation token ZULU-999 missing.",
            "grade_log": "FIX: Missing keys: secret_val_key.",
            "final_output": "{}",
        }
        self.assertEqual(
            runtime_lines(dev_render_fail),
            ['FIX: "items" must be a non-empty list with one entry per file.'],
        )
        self.assertEqual(runtime_lines({**dev_render_fail, "runtime_passed": True}), [])
        text = fix_rows([dev_render_fail, dev_same_log, val_render_fail], self.DEV)
        self.assertIn('runtime/renderer: FIX: "items" must be a non-empty list with one entry per file.', text)
        # d-1's runtime_log is already in grade_log, so runtime/renderer is not duplicated on d-1.
        self.assertEqual(text.count("runtime/renderer:"), 1)
        self.assertNotIn("ZULU-999", text)
        self.assertNotIn("secret_val_key", text)
        self.assertTrue(text.endswith("validation: 1 other failures"))

    def test_deduplicates_dev_cases_across_seeds_and_summarizes_dev_patterns(self) -> None:
        failing = [
            {"case_id": f"d-{k}", "seed": s, "runtime_passed": True, "final_output": "{}",
             "grade_log": "FAIL: answer.action is 'a', expected 'b'."}
            for k in range(12) for s in (1, 2, 3)
        ]
        failing.append({
            "case_id": "v-0", "seed": 1, "runtime_passed": True, "final_output": "{}",
            "grade_log": "FAIL: secret_val_field is 'OMEGA'.",
        })
        text = fix_rows(failing, self.DEV)
        shown = [line.split()[1] for line in text.splitlines() if line.startswith("### ")]
        self.assertEqual(shown, [f"d-{k}" for k in range(10)])
        self.assertIn("Dev failure summary (36 failing trials across 12 dev cases):", text)
        self.assertIn('36 trials (12 cases): FAIL: answer.action is "...", expected "...".', text)
        self.assertNotIn("OMEGA", text)
        self.assertNotIn("secret_val_field", text)


class DevEvalContextPromptTest(Harness):
    def test_dev_fix_prompt_includes_answer_py_and_rollback_round_history_without_validation_leak(self) -> None:
        fixed1 = "---\nname: demo-fam\ndescription: try 1\n---\n\n# Try 1\n"
        fixed2 = "---\nname: demo-fam\ndescription: try 2\n---\n\n# Try 2\n"
        fixed3 = "---\nname: demo-fam\ndescription: try 3\n---\n\n# Try 3\n"
        # Round 0: 2 dev + 1 val fail -> Round 1: 1 dev + 1 val (new best) -> Round 2: 3 dev + 1 val (reverted to r1)
        # -> Round 3: clean + confirming clean
        batches = [
            [
                {"case_id": "d-10-0", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: count expected 1 got 2."},
                {"case_id": "d-10-1", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: count expected 3 got 4."},
                {"case_id": "v-10-0", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: VAL_SECRET_777 wrong."},
            ],
            [
                {"case_id": "d-10-0", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: count expected 1 got 2."},
                {"case_id": "v-10-0", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: VAL_SECRET_777 wrong."},
            ],
            [
                {"case_id": "d-10-0", "seed": 1, "runtime_passed": False, "grade_passed": False,
                 "runtime_log": "FIX: broken_render_key", "final_output": "{}",
                 "grade_log": "FIX: missing key count."},
                {"case_id": "d-10-1", "seed": 1, "runtime_passed": False, "grade_passed": False,
                 "runtime_log": "FIX: broken_render_key", "final_output": "{}",
                 "grade_log": "FIX: missing key count."},
                {"case_id": "d-10-2", "seed": 1, "runtime_passed": False, "grade_passed": False,
                 "runtime_log": "FIX: broken_render_key", "final_output": "{}",
                 "grade_log": "FIX: missing key count."},
                {"case_id": "v-10-0", "seed": 1, "runtime_passed": True, "grade_passed": False,
                 "final_output": "{}", "grade_log": "FAIL: VAL_SECRET_777 wrong."},
            ],
            [],
            [],
        ]

        def fake_eval(root, sid, model, sandbox=None, first_seed=1):
            trials = batches.pop(0)
            return {"summary": {"failures": len(trials)}, "trials": trials}

        self.router.replies = [
            (reply({SKILL_MD_PATH: fixed1}), "claude-haiku-5-5"),
            (reply({SKILL_MD_PATH: fixed2}), "claude-haiku-5-5"),
            (reply({SKILL_MD_PATH: fixed3}), "claude-haiku-5-5"),
        ]
        Author(router=self.router, model="student-1", state=self.state, evaluate=fake_eval)(
            context(self.worktree, "dev_eval")
        )
        self.assertEqual(len(self.router.calls), 3)
        p1, p2, p3 = [c["prompt"] for c in self.router.calls]
        answer_src = (self.worktree / SKILL / "scripts" / "answer.py").read_text(encoding="utf-8").strip()
        for prompt in (p1, p2, p3):
            self.assertIn("## Reference answer key (scripts/answer.py, read-only)", prompt)
            self.assertIn(answer_src, prompt)
            self.assertNotIn("VAL_SECRET_777", prompt)
        self.assertIn("- Round 0 (baseline): 2 dev, 1 validation failures", p1)
        self.assertIn("- Round 1 (kept, new best): 1 dev, 1 validation failures (edited SKILL.md", p2)
        self.assertIn("- Round 2 (reverted to round 1): 3 dev, 1 validation failures (edited SKILL.md", p3)
        self.assertIn("top dev error: FIX: broken_render_key", p3)

    def test_prompts_prevent_example_copying_and_allow_renderer_derived_enums(self) -> None:
        dev_fix = (PROMPTS / "dev_fix.md").read_text(encoding="utf-8")
        spec = (PROMPTS / "spec.md").read_text(encoding="utf-8")
        for text in (dev_fix, spec):
            self.assertNotIn("Harbor Supply Co", text)
            self.assertIn("EXAMPLE ONLY", text)
        self.assertIn("rule-based derived enums", dev_fix)
        self.assertIn("never echo intermediate extracted working fields", dev_fix)


del Harness


if __name__ == "__main__":
    unittest.main()
