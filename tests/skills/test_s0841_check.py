import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0841" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0841_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "patient_id": "PT-1042",
    "visit_date": "2024-03-11",
    "condition": "type 2 diabetes",
    "treatment": "metformin 500 mg daily",
    "record_count": 4,
    "record_status": "complete",
}
CASE = {"input": "Patient PT-1042 ...", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS0841Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_string_count_fails(self):
        bad = dict(EXPECTED, record_count="4")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, record_status="pending")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_altered_condition_fails(self):
        bad = dict(EXPECTED, condition="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + _good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
