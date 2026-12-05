import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1139" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s1139", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Master for Harbor Print Co sent by overnight courier on March 14, 2026; all files included.",
    "expected": {
        "printer": "Harbor Print Co",
        "method": "courier",
        "dispatch_date": "2026-03-14",
        "complete": "yes",
    },
}


class CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, good), [])

    def test_wrong_method_fails(self):
        bad = json.dumps({**CASE["expected"], "method": "mail"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_printer_case_fails(self):
        bad = json.dumps({**CASE["expected"], "printer": "harbor print co"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_bad_date_format_fails(self):
        bad = json.dumps({**CASE["expected"], "dispatch_date": "14/03/2026"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
