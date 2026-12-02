import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0678" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0678", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Topic: Nutrition. Level: introductory. Count: 1.",
    "expected": {"entries": [{"author": "Smith, J.", "year": 2019, "title": "Family Meals", "level": "introductory"}]},
}


class TestS0678Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_year_type_fails(self):
        bad = json.dumps({"entries": [{"author": "Smith, J.", "year": "2019", "title": "Family Meals", "level": "introductory"}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_changed_title_fails(self):
        bad = json.dumps({"entries": [{"author": "Smith, J.", "year": 2019, "title": "x", "level": "introductory"}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        bad = json.dumps(CASE["expected"]) + " extra"
        self.assertTrue(check.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
