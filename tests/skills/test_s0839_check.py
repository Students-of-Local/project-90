import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0839" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0839_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "plan_id": "PL-2041",
    "device_type": "wedge",
    "selected_device_setting": 45,
    "sized_dimension_cm": 12,
    "safety_status": "within_limit",
    "efficacy_status": "adequate",
}
CASE = {"input": "Plan PL-2041 wedge request.", "expected": EXPECTED}


class TestS0839Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_plan_id_fails(self):
        bad = dict(EXPECTED, plan_id="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED, selected_device_setting="45")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, efficacy_status="inadequate")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
