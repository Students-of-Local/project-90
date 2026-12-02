import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1485" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1485_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "ignored",
    "expected": {
        "carrier_name": "Harbor Supply Co",
        "program_name": "Driver Qualification and Training Manual",
        "standard_name": "Sample Carrier Safety Standard 391",
        "items": [
            {"requirement_id": "R1", "compliance": "compliant"},
            {"requirement_id": "R2", "compliance": "non_compliant"},
            {"requirement_id": "R3", "compliance": "non_compliant"},
        ],
        "compliant_count": 1,
        "non_compliant_count": 2,
    },
}

GOOD = json.dumps(CASE["expected"])


class S1485CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], compliant_count=2)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_partial_marked_compliant_fails(self):
        bad = json.loads(GOOD)
        bad["items"][1]["compliance"] = "compliant"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_carrier_fails(self):
        bad = json.loads(GOOD)
        bad["carrier_name"] = "harbor supply co"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
