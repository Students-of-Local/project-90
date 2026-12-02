import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1318" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1318_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


class TestS1318(unittest.TestCase):
    def setUp(self):
        self.expected = {
            "parts": [
                {"part_name": "Drum Unit", "on_hand": 7, "order_needed": False, "order_quantity": 0},
                {"part_name": "Fuser Film", "on_hand": 1, "order_needed": True, "order_quantity": 4},
            ],
            "total_order_cost": 72.0,
        }
        self.case = {"input": "ledger", "expected": self.expected}

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(self.expected)), [])

    def test_wrong_on_hand_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["parts"][0]["on_hand"] = 8
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_cost_fails(self):
        bad = dict(self.expected, total_order_cost=70.0)
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
