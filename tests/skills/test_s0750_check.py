import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0750" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0750_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS0750Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "The witness said she would recieve the package.",
            "expected": {"errors": [{"misspelled": "recieve", "correct": "receive"}]},
        }

    def test_valid_output_passes(self):
        good = json.dumps({"errors": [{"misspelled": "recieve", "correct": "receive"}]})
        self.assertEqual(check_grade(self.case, good), [])

    def test_empty_errors_passes(self):
        case = {"input": "The committee met.", "expected": {"errors": []}}
        self.assertEqual(check_grade(case, json.dumps({"errors": []})), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_error_fails(self):
        self.assertTrue(check_grade(self.case, json.dumps({"errors": []})))

    def test_wrong_correction_fails(self):
        bad = json.dumps({"errors": [{"misspelled": "recieve", "correct": "recieve"}]})
        self.assertTrue(check_grade(self.case, bad))

    def test_wrong_type_fails(self):
        bad = json.dumps({"errors": [{"misspelled": 1, "correct": "receive"}]})
        self.assertTrue(check_grade(self.case, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"errors": [{"misspelled": "recieve", "correct": "receive", "note": "x"}]})
        self.assertTrue(check_grade(self.case, bad))

    def test_fenced_output_fails(self):
        bad = "```json\n{\"errors\": []}\n```"
        self.assertTrue(check_grade(self.case, bad))


if __name__ == "__main__":
    unittest.main()
