import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0874" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0874_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "patient_name": "Harbor Ellis", "unit": "Cedar Ward B", "temperature_c": 36.8,
    "pulse_bpm": 78, "systolic_mmhg": 122, "diastolic_mmhg": 80,
    "respirations_per_min": 16, "meals_taken": 2, "meals_scheduled": 3,
    "intake": "partial", "behavior": "restless", "agitation_episodes": 1,
    "goal_status": "partially met", "medication_given": "Lorazine",
    "doses_given": 2, "doses_ordered": 2, "discharge_plan_status": "in progress",
    "target_discharge_date": "2026-04-02",
}
CASE = {"input": "shift log", "expected": EXPECTED}


class TestS0874Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_intake_fails(self):
        bad = dict(EXPECTED, intake="full")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, pulse_bpm="78")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_case_name_fails(self):
        bad = dict(EXPECTED, patient_name="harbor ellis")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "unit"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
