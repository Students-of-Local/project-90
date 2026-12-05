import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1139" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1139_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "transmittal log",
    "expected": {
        "publication": "Harbor Quarterly Review",
        "printer": "Lindqvist Print Co",
        "delivery_method": "ftp",
        "dispatch_date": "2026-03-04",
        "receipt_status": "received",
        "file_count": 2,
        "total_pages": 1150,
    },
}

GOOD = json.dumps(CASE["expected"])


class S1139CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_pages=1151)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], file_count="2")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = dict(CASE["expected"], publication="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
