import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0430" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0430", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Harbor Ridge Array has 400 modules rated 400 W each.",
    "expected": {
        "system_name": "Harbor Ridge Array",
        "dc_capacity_kw": 160.0,
        "annual_ac_energy_kwh": 220236.7,
        "capacity_factor_percent": 15.7,
        "performance_ratio": 0.7866,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestCheck(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_name_fails(self):
        bad = json.dumps(dict(CASE["expected"], system_name="x"))
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_energy_fails(self):
        bad = json.dumps(dict(CASE["expected"], annual_ac_energy_kwh=220236.3))
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps(dict(CASE["expected"], dc_capacity_kw="160.0"))
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
