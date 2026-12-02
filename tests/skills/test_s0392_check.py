import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0392" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project": "Riverside Clinic Annex",
    "waste_pct": 5,
    "members": [
        {"mark": "F1", "element": "footing", "quantity": 4, "length_ft": 4, "length_inch": 0, "width_ft": 4, "width_inch": 0, "depth_in": 12, "mix_psi": "3000"},
        {"mark": "S1", "element": "slab", "quantity": 1, "length_ft": 20, "length_inch": 6, "width_ft": 10, "width_inch": 0, "depth_in": 5, "mix_psi": "3500"},
        {"mark": "W1", "element": "wall", "quantity": 2, "length_ft": 10, "length_inch": 0, "width_ft": 0, "width_inch": 8, "depth_in": 96, "mix_psi": "4000"},
        {"mark": "F2", "element": "footing", "quantity": 2, "length_ft": 3, "length_inch": 6, "width_ft": 3, "width_inch": 6, "depth_in": 10, "mix_psi": "3000"},
    ],
}

TEXT = (
    "Project: Riverside Clinic Annex. Sheet S-101. General notes: allow 5% waste on all concrete.\n"
    "F1 footing 4, 4'-0\" x 4'-0\" x 12\", 3000 psi\n"
    "S1 slab 1, 20'-6\" x 10'-0\" x 5\", 3500 psi\n"
    "W1 wall 2, 10'-0\" x 0'-8\" x 96\", 4000 psi\n"
    "F2 footing 2, 3'-6\" x 3'-6\" x 10\", 3000 psi\n"
)


class TestS0392(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_known_values(self):
        self.assertEqual(self.expected["total_volume_cf"], 276.51)
        self.assertEqual([o["order_cy"] for o in self.expected["orders"]], [3.28, 3.32, 4.15, 0.0])
        self.assertEqual(self.expected["total_order_cy"], 10.75)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(TEXT, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["total_order_cy"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = json.loads(self.good)
        bad["project"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["members"][0]["quantity"] = "4"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["members"][0]["mix_psi"] = 3000
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(self.good)
        bad["orders"][2]["order_cy"] = 4.14
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["members"][1]["length_in"] = 247
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_flags_missing_waste(self):
        bad = json.loads(self.good)
        bad["orders"][0]["order_cy"] = 3.13
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_runtime_flags_bad_volume(self):
        bad = json.loads(self.good)
        bad["members"][0]["volume_cf"] = 16.0
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_fenced_valid_ok(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_second_example(self):
        facts = {
            "project": "Harbor Supply Co Warehouse",
            "waste_pct": 7.5,
            "members": [
                {"mark": "GB1", "element": "grade_beam", "quantity": 3, "length_ft": 18, "length_inch": 4, "width_ft": 1, "width_inch": 2, "depth_in": 24, "mix_psi": "4500"},
            ],
        }
        exp = ans.answer(facts)
        case = {"input": "Harbor Supply Co Warehouse GB1 grade beam 7.5% waste", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        bad = dict(exp)
        bad["project"] = "Harbor supply co warehouse"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
