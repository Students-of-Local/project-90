from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest

check_path = Path(__file__).resolve().parents[2] / "skills" / "s1255" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1255_check", str(check_path))
s1255_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s1255_check)
check_runtime = s1255_check.check_runtime
check_grade = s1255_check.check_grade

answer_path = Path(__file__).resolve().parents[2] / "skills" / "s1255" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("s1255_ans", str(answer_path))
s1255_ans = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(s1255_ans)
answer = s1255_ans.answer


class TestS1255Check(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "batch_id": "BATCH-2026-081",
            "clerk_name": "Marcus Vance",
            "log_date": "2026-04-12",
            "entries": [
                {
                    "item_id": "DTY-001",
                    "task_category": "transcribe_dictation",
                    "audio_quality": "clear",
                    "duration_minutes": 25,
                    "session_remaining_minutes": 60,
                    "is_certified": "not_applicable",
                    "typo_count": 0,
                    "address_verified": "not_applicable",
                    "signature_present": "not_applicable",
                    "target_department": "judge_chambers",
                    "appointment_time_iso": "1970-01-01T00:00:00Z",
                    "calendar_conflict": "no"
                },
                {
                    "item_id": "DTY-002",
                    "task_category": "proofread_correspondence",
                    "audio_quality": "not_applicable",
                    "duration_minutes": 15,
                    "session_remaining_minutes": 35,
                    "is_certified": "not_applicable",
                    "typo_count": 3,
                    "address_verified": "not_applicable",
                    "signature_present": "not_applicable",
                    "target_department": "judge_chambers",
                    "appointment_time_iso": "1970-01-01T00:00:00Z",
                    "calendar_conflict": "no"
                }
            ]
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "Simulated clerk log text for BATCH-2026-081",
            "facts": self.facts,
            "expected": self.expected
        }

    def test_pass_valid_expected(self):
        valid_output = json.dumps(self.expected)
        runtime_res = check_runtime(self.case["input"], valid_output)
        self.assertEqual(runtime_res, [])
        grade_res = check_grade(self.case, valid_output)
        self.assertEqual(grade_res, [])

    def test_fail_empty_output(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_fail_invalid_json(self):
        self.assertTrue(check_grade(self.case, "not json"))

    def test_fail_dropped_required_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["batch_id"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_first_text_field_x(self):
        bad = copy.deepcopy(self.expected)
        bad["batch_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_field_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad["total_items_processed"] = "two"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_one_character_change(self):
        bad = copy.deepcopy(self.expected)
        bad["schedule_conflict_detected"] = "yes"  # expected was 'no'
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_junk_appended(self):
        valid_output = json.dumps(self.expected) + "\nextra junk"
        self.assertTrue(check_grade(self.case, valid_output))

    def test_fail_item_field_mismatch(self):
        bad = copy.deepcopy(self.expected)
        bad["items"][0]["action_status"] = "deferred"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
