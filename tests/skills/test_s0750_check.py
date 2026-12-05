import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0750" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0750", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": {"words": []},
    "expected": {
        "corrections": [
            {"as_written": "recieved", "correct_spelling": "received", "status": "misspelled"},
            {"as_written": "Harbor", "correct_spelling": "Harbor", "status": "correct"},
        ],
        "misspelled_count": 1,
    },
}


class TestS0750Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], misspelled_count=2)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_changed_case_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["corrections"][1]["as_written"] = "harbor"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
