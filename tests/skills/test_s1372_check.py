import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1372" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1372_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

_EXPECTED = {
    "schedule_id": "SCH-4410",
    "setups": [
        {"run_id": "R-01", "machine": "Line 2", "process": "zinc_plate", "bath_chemistry": "ZN-ACID-3", "rack_type": "Rack H", "current_amps": 45.5, "duration_min": 25, "setup_summary": "standard_setup"},
        {"run_id": "R-02", "machine": "Line 1", "process": "nickel_plate", "bath_chemistry": "NI-SULF-1", "rack_type": "Barrel", "current_amps": 120.0, "duration_min": 60, "setup_summary": "high_current_long_cycle_setup"},
    ],
}
_CASE = {"input": "schedule text", "expected": _EXPECTED}


class S1372CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(_CASE, json.dumps(_EXPECTED)), [])

    def test_wrong_summary_fails(self):
        bad = json.loads(json.dumps(_EXPECTED))
        bad["setups"][0]["setup_summary"] = "long_cycle_setup"
        self.assertTrue(chk.check_grade(_CASE, json.dumps(bad)))

    def test_string_current_fails(self):
        bad = json.loads(json.dumps(_EXPECTED))
        bad["setups"][1]["current_amps"] = "120.0"
        self.assertTrue(chk.check_grade(_CASE, json.dumps(bad)))

    def test_missing_run_fails(self):
        bad = json.loads(json.dumps(_EXPECTED))
        bad["setups"].pop()
        self.assertTrue(chk.check_grade(_CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(_CASE, ""))


if __name__ == "__main__":
    unittest.main()
