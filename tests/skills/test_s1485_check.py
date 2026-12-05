import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1485" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1485_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Carrier: Harbor Supply Co.",
    "expected": {
        "carrier": "Harbor Supply Co",
        "document_type": "training_testing_program",
        "regulation": "49 CFR 242.101",
        "findings": [
            {"item_id": "TT-01", "status": "compliant"},
            {"item_id": "TT-02", "status": "non_compliant"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S1485CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["findings"][1]["status"] = "compliant"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_yes_no_status_fails(self):
        bad = json.loads(GOOD)
        bad["findings"][0]["status"] = "yes"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_item_fails(self):
        bad = json.loads(GOOD)
        bad["findings"] = bad["findings"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_wrong_carrier_fails(self):
        bad = json.loads(GOOD)
        bad["carrier"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
