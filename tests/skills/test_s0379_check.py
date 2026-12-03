import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0379" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0379", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {
    "project": "Harbor Annex",
    "design": "Two-storey civic annex with curved glass frontage",
    "structure": "Steel moment frame",
    "materials": [{"item": "Brick veneer", "quantity": 4200}],
    "color": "Slate grey with white trim",
    "equipment": ["Passenger elevator"],
    "estimated_cost_usd": 2450000,
    "construction_weeks": 52,
}
CASE = {"input": "brief", "expected": EXPECTED}


class TestS0379Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_string_number_fails(self):
        bad = dict(EXPECTED, construction_weeks="52")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_cost_fails(self):
        bad = dict(EXPECTED, estimated_cost_usd=2450001)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime("brief", "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
