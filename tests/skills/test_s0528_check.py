import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0528" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0528_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "title": "Reading Program Pilot",
    "table": [
        {"group": "control", "measure": "mean", "value": 61.5},
        {"group": "treatment", "measure": "mean", "value": 68.25},
        {"group": "control", "measure": "count", "value": 40},
        {"group": "treatment", "measure": "count", "value": 42},
    ],
    "finding": "treatment_higher",
    "fact_sheet": "Sample sizes were balanced across arms.",
}
CASE = {"input": "study text", "expected": EXPECTED}


def good():
    return json.dumps(EXPECTED)


class TestS0528Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])

    def test_missing_key_fails(self):
        d = json.loads(good())
        del d["finding"]
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_title_fails(self):
        d = json.loads(good())
        d["title"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_string_number_fails(self):
        d = json.loads(good())
        d["table"][0]["value"] = "61.5"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_finding_fails(self):
        d = json.loads(good())
        d["finding"] = "control_higher"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime("x", ""))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime("x", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
