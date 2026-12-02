import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0626_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "topic architectural history; need 1 source",
    "expected": {
        "course_topic": "architectural history",
        "entries": [{"author": "A. Ortega", "title": "Form and Measure", "year": 1998}],
    },
}

GOOD = '{"course_topic": "architectural history", "entries": [{"author": "A. Ortega", "title": "Form and Measure", "year": 1998}]}'


class TestS0626(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_wrong_year_fails(self):
        bad = GOOD.replace("1998", "1999")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_year_fails(self):
        bad = GOOD.replace("1998", "\"1998\"")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD.replace("}]}", "}], \"note\": \"x\"}")
        self.assertTrue(chk.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
