import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1335" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1335_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "work_order_id": "WO-2291",
    "client": "Harbor Supply Co",
    "report_type": "test",
    "result": "pass",
    "interval_days": 90,
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS1335(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["client"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, interval_days="90")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(EXPECTED, result="fail")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
