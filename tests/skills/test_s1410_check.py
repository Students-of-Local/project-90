import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1410" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1410_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "wo_number": "WO-4417",
    "lot_id": "LT-88213",
    "product": "Harbor Supply Co wafer run A",
    "target_thickness_nm": 120,
    "target_resistivity_ohm_cm": 0.015,
    "operations": [
        {"step_no": 1, "operation": "Oxide growth", "tool": "Furnace F3", "setpoint": 950, "unit": "C", "duration_min": 45, "precedes_check": "no"},
        {"step_no": 2, "operation": "Resist coat", "tool": "Track T2", "setpoint": 2500, "unit": "rpm", "duration_min": 2, "precedes_check": "yes"},
    ],
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS1410Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["lot_id"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_text_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["wo_number"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["target_thickness_nm"] = "120"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_reordered_ops_fail(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["operations"].reverse()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime("packet", ""))


if __name__ == "__main__":
    unittest.main()
