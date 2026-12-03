import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0333" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0333_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS0333Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Segment Harbor Supply Co Floor 3 has capacity 240 units, demand 198 units, target utilization 75%, growth headroom 10%.",
            "expected": {
                "segment": "Harbor Supply Co Floor 3",
                "required_units": 291,
                "current_units": 240,
                "action": "grow",
            },
        }
        self.good = json.dumps(self.case["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_wrong_required_fails(self):
        bad = json.dumps({**self.case["expected"], "required_units": 290})
        self.assertTrue(check_grade(self.case, bad))

    def test_wrong_action_fails(self):
        bad = json.dumps({**self.case["expected"], "action": "keep"})
        self.assertTrue(check_grade(self.case, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**self.case["expected"], "required_units": "291"})
        self.assertTrue(check_grade(self.case, bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(self.case["input"], ""))

    def test_extra_prose_fails(self):
        self.assertTrue(check_runtime(self.case["input"], "Here: " + self.good))


if __name__ == "__main__":
    unittest.main()
