import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1134" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1134_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Project: Harbor Atlas 2026\nCover Spread A: awaiting visual check\nIndex Pages: visual confirmed",
    "expected": {
        "project_name": "Harbor Atlas 2026",
        "items": [
            {"item_name": "Cover Spread A", "open_modifications": 0, "awaiting_visual_check": "yes"},
            {"item_name": "Index Pages", "open_modifications": 0, "awaiting_visual_check": "no"},
        ],
        "total_awaiting_visual_check": 1,
    },
}


class S1134CheckTests(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_awaiting_visual_check=2)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(self.good())
        bad["items"][0]["open_modifications"] = "0"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_flag_fails(self):
        bad = json.loads(self.good())
        bad["items"][1]["awaiting_visual_check"] = "yes"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
