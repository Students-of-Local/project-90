import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0116" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0116_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "risk_id": "R-101",
    "classification": "substandard",
    "value_factor": 0.70,
    "adjusted_value": 35000.00,
    "endorsements": ["E-17"],
    "rating_decision": "Apply substandard-B rating",
}
CASE = {"input": {"base_value": 50000}, "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS0116(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + _good() + "\n```"))

    def test_missing_key_fails(self):
        d = dict(EXPECTED); del d["endorsements"]
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_string_number_fails(self):
        d = dict(EXPECTED); d["value_factor"] = "0.70"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_value_fails(self):
        d = dict(EXPECTED); d["adjusted_value"] = 35000.01
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_endorsements_fails(self):
        d = dict(EXPECTED); d["endorsements"] = []
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_extra_key_fails(self):
        d = dict(EXPECTED); d["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(d)))

    def test_text_changed_fails(self):
        d = dict(EXPECTED); d["risk_id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
