"""Unit tests for s0352 check.py and answer.py."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "s0352"
CHECK_PATH = SKILL_DIR / "scripts" / "check.py"
ANSWER_PATH = SKILL_DIR / "scripts" / "answer.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_mod = load_module("check_s0352", CHECK_PATH)
answer_mod = load_module("answer_s0352", ANSWER_PATH)


class TestS0352Check(unittest.TestCase):
    def setUp(self):
        self.facts_sample = {
            "change_id": "CHG-5001",
            "target_system": "inventory-pg",
            "change_type": "schema_migration",
            "baseline_p99_latency_ms": 25.1,
            "post_change_p99_latency_ms": 28.34,
            "max_allowed_latency_ms": 35.0,
            "error_count": 0,
            "row_discrepancy_count": 0,
        }
        self.expected = answer_mod.answer(self.facts_sample)
        self.case = {
            "input": "Change ID CHG-5001 on inventory-pg...",
            "facts": self.facts_sample,
            "expected": self.expected,
        }

    def test_answer_matches_check_grade(self):
        output_str = json.dumps(self.expected)
        errors = check_mod.check_grade(self.case, output_str)
        self.assertEqual(errors, [])

    def test_runtime_passes(self):
        output_str = json.dumps(self.expected)
        fixes = check_mod.check_runtime(self.case["input"], output_str)
        self.assertEqual(fixes, [])

    def test_empty_output_fails(self):
        self.assertTrue(check_mod.check_grade(self.case, ""))

    def test_dropped_required_field_fails(self):
        bad = dict(self.expected)
        del bad["deployment_action"]
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_set_to_x_fails(self):
        bad = dict(self.expected)
        bad["change_id"] = "x"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_field_changed_type_fails(self):
        bad = dict(self.expected)
        bad["rollback_required"] = True  # boolean instead of string "YES"/"NO"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_one_character_changed_fails(self):
        bad = dict(self.expected)
        bad["target_system"] = bad["target_system"] + "1"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_slight_numeric_drift_fails(self):
        bad = dict(self.expected)
        bad["latency_delta_ms"] = round(bad["latency_delta_ms"] + 0.02, 2)
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(self.expected)
        bad["unauthorized_field"] = "junk"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_failure_conditions_logic(self):
        failing_facts = {
            "change_id": "CHG-5002",
            "target_system": "payments-db",
            "change_type": "engine_upgrade",
            "baseline_p99_latency_ms": 50.0,
            "post_change_p99_latency_ms": 80.0,
            "max_allowed_latency_ms": 70.0,
            "error_count": 1,
            "row_discrepancy_count": 5,
        }
        ans = answer_mod.answer(failing_facts)
        self.assertEqual(ans["latency_status"], "FAIL")
        self.assertEqual(ans["data_integrity_status"], "FAIL")
        self.assertEqual(ans["error_status"], "FAIL")
        self.assertEqual(ans["overall_result"], "FAILED")
        self.assertEqual(ans["rollback_required"], "YES")
        self.assertEqual(ans["deployment_action"], "TRIGGER_ROLLBACK")


if __name__ == "__main__":
    unittest.main()
