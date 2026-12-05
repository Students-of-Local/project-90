"""Tests for dev_eval FAIL: diagnostics, bare file-map reply parsing, and facts_schema boilerplate repair."""
from __future__ import annotations

import json
import unittest

from p90.factory.author import fix_lines, fix_rows, parse_reply, repair_facts_schema
from p90.factory.generate import facts_schema_problem
from p90.factory.queue import QueueError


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


if __name__ == "__main__":
    unittest.main()
