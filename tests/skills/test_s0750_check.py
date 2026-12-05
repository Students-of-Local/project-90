import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0750" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0750_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Transcript ID: CR-2041-B",
    "expected": {
        "transcript_id": "CR-2041-B",
        "correction_count": 1,
        "corrections": [{"line": 3, "found": "recieve", "correct": "receive"}],
    },
}


class S0750CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_correct_spelling_fails(self):
        bad = dict(CASE["expected"])
        bad["corrections"] = [{"line": 3, "found": "recieve", "correct": "recieve"}]
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_count_mismatch_fails(self):
        bad = dict(CASE["expected"])
        bad["correction_count"] = 0
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {"transcript_id": "CR-2041-B", "correction_count": 1}
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
