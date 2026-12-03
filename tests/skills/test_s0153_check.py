import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0153" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0153_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {"input": "x", "expected": {"lane": "Harbor Supply Co", "total_cost": 4200.0, "cost_per_load": 1400.0}}


class T(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps({"lane": "Harbor Supply Co", "total_cost": 4200.0, "cost_per_load": 1400.0})
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_total_fails(self):
        out = json.dumps({"lane": "Harbor Supply Co", "total_cost": 4000.0, "cost_per_load": 1400.0})
        self.assertTrue(mod.check_grade(CASE, out))

    def test_string_number_fails(self):
        out = json.dumps({"lane": "Harbor Supply Co", "total_cost": "4200", "cost_per_load": 1400.0})
        self.assertTrue(mod.check_grade(CASE, out))


if __name__ == "__main__":
    unittest.main()
