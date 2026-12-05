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


class S0750CheckTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Transcript: The witness stated that the deposition was recieved on Monday.",
            "expected": {
                "error_count": 1,
                "corrections": [{"misspelled": "recieved", "correction": "received"}],
            },
        }
        self.good = json.dumps(self.case["expected"])

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_empty_corrections_with_count_fails(self):
        bad = json.dumps({"error_count": 1, "corrections": []})
        self.assertTrue(check_grade(self.case, bad))

    def test_count_mismatch_fails(self):
        bad = json.dumps({"error_count": 2, "corrections": self.case["expected"]["corrections"]})
        self.assertTrue(check_grade(self.case, bad))

    def test_wrong_correction_fails(self):
        bad = json.dumps({"error_count": 1, "corrections": [{"misspelled": "recieved", "correction": "recieved"}]})
        self.assertTrue(check_grade(self.case, bad))

    def test_string_count_fails(self):
        bad = json.dumps({"error_count": "1", "corrections": self.case["expected"]["corrections"]})
        self.assertTrue(check_grade(self.case, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(self.case["input"], "```json\n" + self.good + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
