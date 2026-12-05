from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

checker_path = Path(__file__).resolve().parents[2] / "skills" / "s0816" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", checker_path)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

check_runtime = checker.check_runtime
check_grade = checker.check_grade


class TestS0816Checker(unittest.TestCase):
    def setUp(self) -> None:
        self.valid_facts = {
            "record_id": "REC-10294",
            "patient_full_name": "Hannah Morgan",
            "encounter_date": "2026-04-18",
            "gestational_age_weeks": 39,
            "fetal_heart_rate_bpm": 142,
            "cervical_dilation_cm": 5.0,
            "systolic_bp_mmhg": 122,
            "diastolic_bp_mmhg": 78,
            "narrative_summary": "G1P0 at 39 weeks admitted in active labor. Cervix 5 cm dilated, 80% effaced. FHT baseline 142 bpm with moderate variability.",
        }
        self.expected_answer = {
            "record_id": "REC-10294",
            "patient_full_name": "Hannah Morgan",
            "encounter_date": "2026-04-18",
            "gestational_age_weeks": 39,
            "fetal_heart_rate_bpm": 142,
            "cervical_dilation_cm": 5.0,
            "systolic_bp_mmhg": 122,
            "diastolic_bp_mmhg": 78,
            "triage_acuity": "routine",
            "transfer_narrative_summary": "G1P0 at 39 weeks admitted in active labor. Cervix 5 cm dilated, 80% effaced. FHT baseline 142 bpm with moderate variability.",
        }
        self.case = {
            "input": "dummy clinical note",
            "expected": self.expected_answer,
        }

    def test_valid_output(self) -> None:
        output_str = json.dumps(self.expected_answer)
        self.assertEqual(check_runtime(self.case["input"], output_str), [])
        self.assertEqual(check_grade(self.case, output_str), [])

    def test_empty_output(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field(self) -> None:
        bad = dict(self.expected_answer)
        del bad["transfer_narrative_summary"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_x(self) -> None:
        bad = dict(self.expected_answer)
        bad["record_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_change(self) -> None:
        bad = dict(self.expected_answer)
        bad["gestational_age_weeks"] = "39"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_changed(self) -> None:
        bad = dict(self.expected_answer)
        bad["patient_full_name"] = "Hannah Norgan"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_numeric_float_difference(self) -> None:
        bad = dict(self.expected_answer)
        bad["cervical_dilation_cm"] = 5.1
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended(self) -> None:
        output_str = json.dumps(self.expected_answer) + " extra trailing junk"
        self.assertTrue(check_grade(self.case, output_str))


if __name__ == "__main__":
    unittest.main()
