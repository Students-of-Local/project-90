import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1372" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "schedule_no": "PS-2231",
    "jobs": [
        {"job_no": "J-4412", "part_name": "Hinge bracket", "customer": "Harbor Supply Co", "due_date": "Tue 14 Oct", "finish": "zinc", "material": "steel", "qty": 1200, "length_mm": 35, "thickness_um": 8},
        {"job_no": "J-4413", "part_name": "Door handle", "customer": "Larkin Hardware", "due_date": "Tue 14 Oct", "finish": "nickel", "material": "brass", "qty": 90, "length_mm": 120, "thickness_um": 12},
        {"job_no": "J-4414", "part_name": "Knob cap", "customer": "Delmar Fixtures", "due_date": "Wed 15 Oct", "finish": "chrome", "material": "plastic_abs", "qty": 40, "length_mm": 30, "thickness_um": 2},
        {"job_no": "J-4415", "part_name": "Lug", "customer": "Orrin Electric", "due_date": "Wed 15 Oct", "finish": "tin", "material": "aluminum", "qty": 501, "length_mm": 40, "thickness_um": 5},
    ],
}
INPUT = (
    "PRODUCTION SCHEDULE PS-2231\n"
    "J-4412 | Hinge bracket | Harbor Supply Co | Zn | steel | 1,200 | 35 | 8 | Tue 14 Oct\n"
    "J-4413 | Door handle | Larkin Hardware | nickel | brass | 90 | 120 | 12 | Tue 14 Oct\n"
    "J-4414 | Knob cap | Delmar Fixtures | Cr | ABS plastic | 40 | 30 | 2 | Wed 15 Oct\n"
    "J-4415 | Lug | Orrin Electric | Sn | Al | 501 | 40 | 5 | Wed 15 Oct\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS1372(unittest.TestCase):
    def test_answer_values(self):
        j = EXPECTED["jobs"]
        self.assertEqual(j[0]["loads"], 3)
        self.assertEqual(j[0]["minutes_per_load"], 16)
        self.assertEqual(j[0]["rack_type"], "barrel")
        self.assertEqual(j[1]["setup_change"], "line_change")
        self.assertEqual(j[2]["setup_change"], "same_line")
        self.assertEqual(j[2]["rack_type"], "rack")
        self.assertEqual(j[3]["loads"], 2)
        self.assertEqual(j[3]["rack_type"], "barrel")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_whole_float_passes(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][0]["loads"] = 3.0
        self.assertEqual(check.check_grade(CASE, json.dumps(out)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_dropped_field_fails(self):
        out = copy.deepcopy(EXPECTED)
        del out["jobs"][1]["line"]
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_first_text_x_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["schedule_no"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_wrong_type_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][0]["loads"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))
        out["jobs"][0]["loads"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_rounded_down_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][0]["loads"] = 2
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_wrong_minutes_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][1]["minutes_per_load"] = 12
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_char_change_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][2]["job_no"] = "J-4415"
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_reorder_fails(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"].reverse()
        self.assertTrue(check.check_grade(CASE, json.dumps(out)))

    def test_bad_setup_change_runtime(self):
        out = copy.deepcopy(EXPECTED)
        out["jobs"][1]["setup_change"] = "same_line"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(out)))


if __name__ == "__main__":
    unittest.main()
