import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1370" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1370_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Job JOB-4471, Mild Steel, MIG, 6.0 mm, heat input 1.2 kJ/mm, arc efficiency 80%, voltage 24.0 V, wire feed 7.5 m/min, gas 16.0 L/min.",
    "expected": {
        "job_id": "JOB-4471", "process": "MIG", "base_metal": "Mild Steel",
        "thickness_mm": 6.0, "amperage_a": 250.0, "voltage_v": 24.0,
        "wire_feed_m_min": 7.5, "travel_speed_mm_s": 4.0, "gas_flow_l_min": 16.0,
    },
}


class S1370CheckTest(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_amperage_fails(self):
        bad = dict(CASE["expected"], amperage_a=300.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], voltage_v="24.0")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_case_fails(self):
        bad = dict(CASE["expected"], base_metal="mild steel")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
