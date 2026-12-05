import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1305" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1305_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "client": "Harbor Supply Co",
    "job": "Deck Rebuild",
    "materials_total": 581.0,
    "labor_total": 1980.0,
    "subtotal": 2561.0,
    "markup_amount": 384.15,
    "total": 2945.15,
}
CASE = {"input": "unused", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS1305Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total=2945.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_number_as_string_fails(self):
        bad = dict(EXPECTED, total="2945.15")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_changed_client_name_fails(self):
        bad = dict(EXPECTED, client="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
