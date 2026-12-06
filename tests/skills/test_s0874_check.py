from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest


checker_path = Path(__file__).resolve().parents[2] / "skills" / "s0874" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0874_check", checker_path)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

answer_path = Path(__file__).resolve().parents[2] / "skills" / "s0874" / "scripts" / "answer.py"
spec_ans = importlib.util.spec_from_file_location("s0874_answer", answer_path)
answer_mod = importlib.util.module_from_spec(spec_ans)
spec_ans.loader.exec_module(answer_mod)


class TestS0874Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "patient_id": "PT-9932",
            "patient_name": "Lawrence Talbot",
            "shift_date": "2026-06-15",
            "systolic_bp": 135,
            "diastolic_bp": 84,
            "heart_rate_bpm": 80,
            "respiratory_rate_bpm": 16,
            "temperature_f": 98.6,
            "meal_percentage_consumed": 60,
            "fluid_intake_ml": 1500,
            "agitation_level": "mild",
            "social_interaction": "withdrawn",
            "mood_affect": "anxious",
            "goal_progress": "stable",
            "medication_adherence": "full",
            "therapy_session_attended": "yes",
            "readiness_status": "not_ready",
        }
        self.expected = answer_mod.answer(self.facts)
        self.case = {
            "input": "Shift notes for PT-9932",
            "expected": self.expected,
        }

    def test_valid_answer_passes(self) -> None:
        valid_json = json.dumps(self.expected)
        self.assertEqual(checker.check_runtime(self.case["input"], valid_json), [])
        self.assertEqual(checker.check_grade(self.case, valid_json), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(checker.check_runtime(self.case["input"], ""))
        self.assertTrue(checker.check_grade(self.case, ""))

    def test_dropped_required_field_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        del bad["vital_signs"]
        bad_json = json.dumps(bad)
        self.assertTrue(checker.check_runtime(self.case["input"], bad_json))
        self.assertTrue(checker.check_grade(self.case, bad_json))

    def test_first_text_field_set_to_x_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["patient_id"] = "x"
        bad_json = json.dumps(bad)
        self.assertEqual(checker.check_runtime(self.case["input"], bad_json), [])
        self.assertTrue(checker.check_grade(self.case, bad_json))

    def test_field_changed_type_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["vital_signs"]["systolic_bp"] = "135"
        bad_json = json.dumps(bad)
        self.assertTrue(checker.check_runtime(self.case["input"], bad_json))
        self.assertTrue(checker.check_grade(self.case, bad_json))

    def test_one_character_changed_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["vital_signs"]["temperature_f"] = 98.7
        bad_json = json.dumps(bad)
        self.assertEqual(checker.check_runtime(self.case["input"], bad_json), [])
        self.assertTrue(checker.check_grade(self.case, bad_json))

    def test_junk_appended_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["unexpected_field"] = "junk"
        bad_json = json.dumps(bad)
        self.assertTrue(checker.check_runtime(self.case["input"], bad_json))
        self.assertTrue(checker.check_grade(self.case, bad_json))


if __name__ == "__main__":
    unittest.main()
