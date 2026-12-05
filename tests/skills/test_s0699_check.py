import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0699" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0699_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Student PS-40182 (Mara Velden). IEP dated 2026-01-09. Parent signature absent. Evaluation report on file. Required 120 min/week; logged entries total 90.",
    "expected": {
        "student_id": "PS-40182",
        "record_status": "incomplete",
        "missing_items": ["parent_signature"],
        "inconsistent_items": ["service_minutes_mismatch"],
        "total_service_minutes_logged": 90,
        "total_service_minutes_required": 120,
    },
}


def _good():
    return json.dumps(CASE["expected"])


class TestS0699Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + _good() + "\n```"))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], record_status="complete_and_accurate")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_missing_item_fails(self):
        bad = dict(CASE["expected"], missing_items=[])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_service_minutes_logged="90")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_digit_fails(self):
        bad = dict(CASE["expected"], total_service_minutes_logged=91)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_student_id_case_fails(self):
        bad = dict(CASE["expected"], student_id="ps-40182")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_unknown_item(self):
        bad = dict(CASE["expected"], missing_items=["made_up"])
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
