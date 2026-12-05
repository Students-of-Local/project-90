import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0626_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "packet",
    "expected": {
        "course": "History of Modern Housing",
        "entries": [
            {"author": "Halvorsen, M.", "title": "Dwelling Forms of the Interwar Period", "year": 1998, "publisher": "Marlow Architectural Press", "assigned": "yes"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0626(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_year_type_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["year"] = "1998"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_assigned_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["assigned"] = "no"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_non_object(self):
        self.assertTrue(check_runtime("packet", "[]"))


if __name__ == "__main__":
    unittest.main()
