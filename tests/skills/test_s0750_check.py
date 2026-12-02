import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0750" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0750_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


CASE = {
    "input": "Transcript: Hearing Volume 2",
    "expected": {
        "transcript": "Hearing Volume 2",
        "corrections": [{"transcribed": "recieve", "correct": "receive"}],
    },
}


class S0750CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_missing_correction_fails(self):
        bad = json.dumps({"transcript": "Hearing Volume 2", "corrections": []})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_word_fails(self):
        bad = json.dumps({"transcript": "Hearing Volume 2", "corrections": [{"transcribed": "recieve", "correct": "recieve"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
