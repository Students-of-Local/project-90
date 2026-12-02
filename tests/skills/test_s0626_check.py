import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0626_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "course and sources",
    "expected": {
        "course_title": "Theories of Built Form",
        "count": 1,
        "entries": [{"author": "Lena Ortiz", "title": "Ground Plans in Practice", "year": 2019, "kind": "book"}],
    },
}


class TestS0626(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(chk.check_grade(CASE, out), [])

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], count=2)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_changed_title_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["entries"][0]["title"] = "x"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
