import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1472_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Delay logged at Harbor Yard, train K-412, 2026-03-14, scheduled 09:00, departed 10:05.",
    "expected": {
        "kind": "delay",
        "yard": "Harbor Yard",
        "train_symbol": "K-412",
        "date": "2026-03-14",
        "duration_minutes": 55,
        "delay_minutes": 65,
        "report_summary": "Delay report prepared.",
    },
}


class TestS1472Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_wrong_delay_fails(self):
        bad = dict(CASE["expected"], delay_minutes=55)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_kind_fails(self):
        bad = dict(CASE["expected"], kind="accident")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], duration_minutes="55")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
