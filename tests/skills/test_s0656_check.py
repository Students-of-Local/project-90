import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0656" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0656_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "course_topic": "Comparative Urban Policy",
    "entries": [
        {"title": "Cities by Design", "author": "R. Alder", "year": 2016, "source": "Harbor Press", "type": "book"}
    ],
}
CASE = {"input": "ignored", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0656Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_year_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["year"] = "2016"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_title_fails(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " extra"))

    def test_extra_entry_fails(self):
        bad = json.loads(GOOD)
        bad["entries"].append(dict(bad["entries"][0]))
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_rejects_bad_type(self):
        bad = json.loads(GOOD)
        bad["entries"][0]["type"] = "video"
        self.assertTrue(check_runtime(None, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
