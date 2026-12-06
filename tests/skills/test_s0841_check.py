from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0841" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0841", CHECK_PATH)
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)
check_runtime = check_mod.check_runtime
check_grade = check_mod.check_grade

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0841" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("answer_s0841", ANSWER_PATH)
ans_mod = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(ans_mod)
answer_fn = ans_mod.answer


class TestS0841Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "patient_id": "PT-4401",
            "encounter_id": "ENC-10928",
            "primary_diagnosis_code": "I25.10",
            "secondary_diagnosis_codes": ["E78.5", "Z87.891"],
            "procedure_codes": ["93000", "99214"],
            "line_items": [
                {"item_description": "Electrocardiogram routine", "billed_amount": 150.0, "approved_amount": 95.0},
                {"item_description": "Level 4 office visit", "billed_amount": 285.5, "approved_amount": 190.5},
            ],
            "cost_variance_threshold": 200.0,
            "study_inclusion_criteria_met": "yes",
            "informed_consent_signed": "yes",
            "vital_signs_recorded": "yes",
            "treatment_plan_documented": "yes",
            "follow_up_scheduled": "yes",
        }
        self.expected = answer_fn(self.facts)
        self.case = {
            "input": "Patient record text...",
            "facts": self.facts,
            "expected": self.expected,
        }

    def test_valid_answer_passes(self) -> None:
        out_str = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], out_str), [])
        self.assertEqual(check_grade(self.case, out_str), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_required_key(self) -> None:
        bad = copy.deepcopy(self.expected)
        del bad["cost_variance_amount"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_set_to_x(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["patient_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["total_billed_amount"] = str(bad["total_billed_amount"])
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_character_changed_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["encounter_id"] = bad["encounter_id"] + "A"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_small_numeric_difference_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["total_billed_amount"] += 0.05
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_property_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["extra_field"] = "junk"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        bad = json.dumps(self.expected) + "\n[JUNK]"
        self.assertTrue(check_grade(self.case, bad))


if __name__ == "__main__":
    unittest.main()
