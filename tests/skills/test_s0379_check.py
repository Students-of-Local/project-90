import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0379" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0379_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {"project_name": "Harbor Annex Library", "design": "Terraced Courtyard", "structure": "Steel Frame", "materials": "Cross-laminated timber, glass", "color": "Warm Ochre", "equipment": "Rooftop HVAC unit", "estimated_cost_usd": 2330000, "construction_weeks": 48}
CASE = {"input": "Project sheet: Harbor Annex Library ...", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0379Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_cost_fails(self):
        bad = dict(EXPECTED, estimated_cost_usd=233000)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_float_cost_fails(self):
        bad = dict(EXPECTED, estimated_cost_usd=2330000.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_lowercased_name_fails(self):
        bad = dict(EXPECTED, project_name="harbor annex library")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "color"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_non_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
