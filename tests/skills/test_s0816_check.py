import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0816" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0816_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "patient_id": "PT-4471",
    "encounter_date": "2026-02-10",
    "visit_type": "prenatal",
    "gestational_weeks": 28,
    "status": "stable",
    "next_visit_date": "2026-02-24",
}
CASE = {"input": "irrelevant", "expected": EXPECTED}


class TestS0816Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED, gestational_weeks="28")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(EXPECTED, next_visit_date="2026-02-25")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = dict(EXPECTED, status="ok")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(None, "```json\n{}\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
