import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0626", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Topic: Adaptive reuse. Source: Ilse Varga, 2014, Remaking, Northgate Press, kind: monograph.",
    "expected": {
        "course_topic": "Adaptive reuse",
        "entries": [{"author": "Ilse Varga", "year": 2014, "title": "Remaking", "publisher": "Northgate Press", "format": "book"}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0626(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fence_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_year_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["year"] = "2014"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_changed_title_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_extra_entry_fails(self):
        bad = json.loads(GOOD)
        bad["entries"].append(dict(bad["entries"][0]))
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
