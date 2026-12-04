import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Importer: Harbor Supply Co. Currency: USD. Line 1: Steel fasteners, 12,000, 3.5%, 25%.",
    "expected": {
        "importer": "Harbor Supply Co",
        "currency": "USD",
        "lines": [{"item": "Steel fasteners", "duty_amount": 420.0, "additional_tariff_amount": 3000.0, "total_amount": 3420.0}],
        "total_duty_and_tariff": 3420.0,
    },
}

GOOD = json.dumps({
    "importer": "Harbor Supply Co",
    "currency": "USD",
    "lines": [{"item": "Steel fasteners", "duty_amount": 420.0, "additional_tariff_amount": 3000.0, "total_amount": 3420.0}],
    "total_duty_and_tariff": 3420.0,
})


class TestS0167(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_duty_and_tariff"] = 420.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_percent_string_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][0]["duty_amount"] = "420.0"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "Total is 3420"))

    def test_wrong_importer_fails(self):
        bad = json.loads(GOOD)
        bad["importer"] = "Harbor Supply"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
