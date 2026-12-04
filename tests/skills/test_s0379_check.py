import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0379" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0379_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

EXPECTED = {
    "element": {"name": "Harbor Atrium Canopy", "design_status": "design_development"},
    "structure": {"system": "steel_frame", "span_m": 14.5, "load_kpa": 2.4},
    "materials": {"primary": "S355 hot-rolled steel", "finish": "PT-2 powder coat"},
    "color": {"code": "RAL 7016", "name": "anthracite grey"},
    "equipment": [{"item": "Motorised louvre actuator", "quantity": 4, "line_total": 7500}],
    "estimated_cost": {"total": 378405, "basis": "materials_labour_contingency"},
    "construction_time": {"start_date": "2026-05-04", "end_date": "2026-07-20"},
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS0379(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_wrong_cost_fails(self):
        bad = dict(EXPECTED)
        bad["estimated_cost"] = {"total": 378000, "basis": "materials_labour_contingency"}
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_text_fails(self):
        bad = json.loads(self.good())
        bad["equipment"][0]["quantity"] = "4"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_enum_fails(self):
        bad = json.loads(self.good())
        bad["structure"]["system"] = "timber_frame"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = json.loads(self.good())
        bad["construction_time"]["end_date"] = "2026-02-30"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime("packet", "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
