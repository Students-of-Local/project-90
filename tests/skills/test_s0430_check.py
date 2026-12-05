import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0430" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0430_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS0430Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "facts",
            "expected": {
                "system_name": "Cedar Ridge Array",
                "annual_ac_energy_kwh": 700000.0,
                "performance_ratio": 0.8,
                "specific_yield_kwh_per_kwp": 1450.0,
                "optimization_note": "loss-dominant-temperature",
            },
        }
        self.good = json.dumps(self.case["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_wrong_name_fails(self):
        bad = json.loads(self.good)
        bad["system_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["performance_ratio"] = "0.8"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_bad_note_fails(self):
        bad = json.loads(self.good)
        bad["optimization_note"] = "wrong"
        self.assertTrue(check_runtime("facts", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
