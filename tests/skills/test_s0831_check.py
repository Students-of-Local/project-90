import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0831" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0831", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Septum 11.2 mm (ref 6.0-10.0 mm). LV diameter 45 mm (ref 37-56 mm).",
    "expected": {"measurements": [
        {"name": "septum", "value_mm": 11.2, "low_mm": 6.0, "high_mm": 10.0, "status": "high"},
        {"name": "LV diameter", "value_mm": 45, "low_mm": 37, "high_mm": 56, "status": "normal"},
    ]},
}

GOOD = json.dumps(CASE["expected"])


class TestS0831(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["measurements"][0]["status"] = "normal"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["measurements"][0]["value_mm"] = "11.2"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["measurements"][0]["note"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_fence_wrapped_still_parses(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + GOOD + "\n```"), [])


if __name__ == "__main__":
    unittest.main()
