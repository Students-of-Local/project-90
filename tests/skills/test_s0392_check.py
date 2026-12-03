import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0392" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "TITLE BLOCK: Harbor View Annex   SHEET S-201   FOUNDATION PLAN\n"
    "GENERAL NOTES: 1. Concrete f'c = 4,000 psi. 2. Allow 5% waste. "
    "3. Place 4 in stone base under slab on grade only. 4. Trucks carry 9 cy.\n"
    "F1 | Spread footing | 4 x 4 x 12 | qty 6\n"
    "S1 | Slab on grade | 20 x 15 x 6 | qty 1\n"
    "P1 | Pier pad | 3 x 3 x 10 | qty 4\n"
)
FACTS = {
    "project_name": "Harbor View Annex", "sheet_no": "S-201", "mix_psi": "4000",
    "waste_percent": 5, "base_in": 4, "truck_capacity_cy": 9,
    "elements": [
        {"mark": "F1", "kind": "footing", "length_ft": 4, "width_ft": 4, "thickness_in": 12, "quantity": 6},
        {"mark": "S1", "kind": "slab", "length_ft": 20, "width_ft": 15, "thickness_in": 6, "quantity": 1},
        {"mark": "P1", "kind": "pier", "length_ft": 3, "width_ft": 3, "thickness_in": 10, "quantity": 4},
    ],
}


class TestS0392(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["total_area_sf"], 432.0)
        self.assertEqual(e["total_volume_cf"], 276.0)
        self.assertEqual(e["order_cy"], 10.73)
        self.assertEqual(e["base_stone_cy"], 3.7)
        self.assertEqual(e["trucks"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_whole_float_trucks_passes(self):
        o = copy.deepcopy(self.expected)
        o["trucks"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " x"))

    def test_missing_field_fails(self):
        o = copy.deepcopy(self.expected)
        del o["order_cy"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_values_fail(self):
        for key, val in (("order_cy", 10.74), ("base_stone_cy", 3.71), ("trucks", 3),
                         ("mix_psi", "3000"), ("project_name", "x"), ("trucks", "2"),
                         ("total_volume_cf", 277.0)):
            o = copy.deepcopy(self.expected)
            o[key] = val
            self.assertTrue(check.check_grade(self.case, json.dumps(o)), key)

    def test_element_errors_fail(self):
        o = copy.deepcopy(self.expected)
        o["elements"][1]["kind"] = "footing"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["elements"][0]["mark"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["elements"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_runtime_consistency(self):
        o = copy.deepcopy(self.expected)
        o["total_area_sf"] = 400.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
