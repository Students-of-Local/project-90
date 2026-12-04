import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0699" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0699_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {"students": [{"student_id": "PS-1190", "record_status": "incomplete", "missing_fields": ["date_of_birth"], "inconsistent_fields": ["none"], "action": "request_missing_items"}]}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS0699Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["record_status"] = "complete"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_list_wrong_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["missing_fields"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
