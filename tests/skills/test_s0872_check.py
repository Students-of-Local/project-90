import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0872" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0872_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Client C-114. Initial /s/ in words: 8 of 10 correct, progressing.",
    "expected": {
        "client_code": "C-114",
        "objectives": [{"name": "Initial /s/ in words", "percent_accuracy": 80.0, "status": "progressing"}],
    },
}


class TestS0872(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, good), [])

    def test_wrong_percent_fails(self):
        bad = json.dumps({"client_code": "C-114", "objectives": [{"name": "Initial /s/ in words", "percent_accuracy": 8.0, "status": "progressing"}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = json.dumps({"client_code": "C-114", "objectives": [{"name": "Initial /s/ in words", "percent_accuracy": 80.0, "status": "met"}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
