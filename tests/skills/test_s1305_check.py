import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1305" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1305_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Client Harbor Supply Co. ...",
    "expected": {
        "client": "Harbor Supply Co",
        "materials_subtotal": 390.0,
        "labor_subtotal": 880.0,
        "markup_amount": 127.0,
        "tax_amount": 23.4,
        "total": 1420.4,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1305Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_bad_client_fails(self):
        bad = dict(CASE["expected"], client="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total=1420.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total="1420.4")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "tax_amount"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
