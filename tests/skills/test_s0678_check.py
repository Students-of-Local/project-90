import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0678" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0678_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Course topic: Family Budgeting.",
    "expected": {
        "course_topic": "Family Budgeting",
        "entries": [
            {"title": "Household Ledgers", "author": "M. Pell", "year": 2019, "material_type": "book"}
        ],
    },
}


def _out(obj):
    return json.dumps(obj)


class TestS0678Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _out(CASE["expected"])), [])

    def test_string_year_fails(self):
        bad = json.loads(_out(CASE["expected"]))
        bad["entries"][0]["year"] = "2019"
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_wrong_title_fails(self):
        bad = json.loads(_out(CASE["expected"]))
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_dropped_entry_fails(self):
        bad = {"course_topic": "Family Budgeting", "entries": []}
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
