import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0392" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0392_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Pump House Slab, 12.5 m x 8.0 m x 0.3 m, reinforced concrete.",
    "expected": {
        "structure": "Pump House Slab",
        "dimensions": {"length_m": 12.5, "width_m": 8.0, "height_m": 0.3},
        "materials": [{"material": "concrete", "quantity": 30.0, "unit": "m3"}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0392Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fences_fail(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["materials"][0]["quantity"] = 30.4
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_structure_fails(self):
        bad = json.loads(GOOD)
        bad["structure"] = "x"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["dimensions"]["width_m"] = "8.0"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
