import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1202" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "record_type": "receiving",
    "document_number": "RR-48213",
    "party": "Harbor Supply Co",
    "weight_unit": "kg",
    "lines": [
        {"item_code": "FS-2210", "description": "Hex bolt M10 x 40", "material_type": "component",
         "quantity_counted": 1200, "quantity_rejected": 0, "unit_weight": 0.02, "unit_value": 0.15,
         "quality_grade": "grade_a", "test_reading": 8.8, "spec_min": 8.0, "spec_max": 9.5},
        {"item_code": "RM-0417", "description": "Steel coil 2mm", "material_type": "raw_material",
         "quantity_counted": 40, "quantity_rejected": 5, "unit_weight": 25.5, "unit_value": 31.25,
         "quality_grade": "grade_b", "test_reading": 410, "spec_min": 420, "spec_max": 520},
        {"item_code": "PK-0093", "description": "Carton 12x12", "material_type": "packaging",
         "quantity_counted": 300, "quantity_rejected": 300, "unit_weight": 0.35, "unit_value": 0.8,
         "quality_grade": "grade_c", "test_reading": 3.1, "spec_min": 3.0, "spec_max": 3.1},
    ],
}

INPUT = """RECEIVING REPORT   No. RR-48213
Vendor: Harbor Supply Co    Received at dock 2025-03-11    Weights in kg
Item    | Description       | Type         | Qty Rcvd | Rej | Wt/ea | Price/ea | QC      | Lab (min-max)
FS-2210 | Hex bolt M10 x 40 | component    | 1,200    | 0   | 0.02  | $0.15    | Grade A | 8.8 (8.0-9.5)
RM-0417 | Steel coil 2mm    | raw material | 40       | 5   | 25.5  | $31.25   | Grade B | 410 (420-520)
PK-0093 | Carton 12x12      | packaging    | 300      | 300 | 0.35  | $0.80    | Grade C | 3.1 (3.0-3.1)
Note: carrier left 11:40.
"""


class S1202Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["total_counted"], 1540)
        self.assertEqual(e["total_accepted"], 1235)
        self.assertAlmostEqual(e["total_weight"], 1149.0)
        self.assertAlmostEqual(e["total_value"], 1273.75)
        self.assertEqual(e["lines_out_of_limits"], 1)
        self.assertEqual([l["test_status"] for l in e["lines"]], ["within_limits", "below_min", "within_limits"])
        self.assertEqual([l["disposition"] for l in e["lines"]], ["accept_all", "partial_accept", "reject_all"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["total_value"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["record_type"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["quantity_counted"] = "1200"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["total_counted"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_wrong_status_enum(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][2]["test_status"] = "above_max"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][1]["line_value"] = 1093.74
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["party"] = "Harbor Supply Cp"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_rejected_value_counted(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][2]["line_value"] = 240.0
        bad["total_value"] = 1513.75
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_thousands_comma_dropped_digit(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["quantity_counted"] = 120
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_lines(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"] = list(reversed(bad["lines"]))
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_whole_float_for_integer(self):
        ok = copy.deepcopy(self.expected)
        ok["total_counted"] = 1540.0
        self.assertEqual(check.check_grade(self.case, json.dumps(ok)), [])
        bad = copy.deepcopy(self.expected)
        bad["total_counted"] = 1540.4
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_production_example(self):
        facts = {
            "record_type": "production", "document_number": "PR-7731", "party": "Line 3 Extrusion",
            "weight_unit": "lb",
            "lines": [
                {"item_code": "AL-6063", "description": "Aluminum extrusion 40mm", "material_type": "finished_goods",
                 "quantity_counted": 850, "quantity_rejected": 34, "unit_weight": 3.2, "unit_value": 12.4,
                 "quality_grade": "grade_b", "test_reading": 212.5, "spec_min": 205, "spec_max": 212.5},
                {"item_code": "PK-0210", "description": "Shrink wrap roll", "material_type": "packaging",
                 "quantity_counted": 24, "quantity_rejected": 2, "unit_weight": 6.75, "unit_value": 18,
                 "quality_grade": "grade_a", "test_reading": 0.8, "spec_min": 0.5, "spec_max": 1.2},
            ],
        }
        text = ("PRODUCTION LOG PR-7731 - Line 3 Extrusion - produced on line, weights in lb\n"
                "AL-6063 Aluminum extrusion 40mm finished goods made 850, scrap 34, 3.2 lb each, $12.40, Grade B, tensile 212.5 (205-212.5)\n"
                "PK-0210 Shrink wrap roll packaging made 24, scrap 2, 6.75 lb each, $18.00, Grade A, gauge 0.8 (0.5-1.2)\n")
        exp = ans.answer(facts)
        case = {"input": text, "expected": exp}
        self.assertEqual(exp["lines"][0]["test_status"], "within_limits")
        self.assertAlmostEqual(exp["lines"][0]["line_value"], 10118.4)
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        bad = copy.deepcopy(exp)
        bad["lines"][0]["test_status"] = "above_max"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
