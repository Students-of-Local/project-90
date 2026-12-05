import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1370" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1370_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

GOOD = {
    "job_number": "JB-4471", "part_name": "Bracket Assembly", "process": "mig",
    "current_a": 163.6, "voltage_v": 22.0, "wire_feed_m_per_min": 1.6,
    "travel_speed_mm_per_min": 400.0, "gas_flow_l_per_min": 15.0,
    "heat_input_kj_per_mm": 0.9,
}
CASE = {"input": "job", "expected": GOOD}


class TestS1370(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["current_a"]
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_wrong_process_fails(self):
        bad = dict(GOOD, process="tig")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_text_fails(self):
        bad = dict(GOOD, part_name="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, current_a="163.6")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(None, ""))


if __name__ == "__main__":
    unittest.main()
