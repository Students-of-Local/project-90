import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0723" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0723_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": {},
    "expected": {
        "console": "VC-4 Console",
        "channel": "Harbor Feed",
        "adjustments": [
            {"name": "fidelity", "status": "within", "correction": 0.0},
            {"name": "brightness", "status": "below", "correction": 2.0},
        ],
    },
}


class S0723CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, good), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["adjustments"][1]["status"] = "above"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_correction_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["adjustments"][1]["correction"] = 2.1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
