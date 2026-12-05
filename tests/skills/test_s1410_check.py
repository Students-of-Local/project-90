import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1410" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

INPUT = (
    "WORK ORDER WO-48213   Lot: LT-7731-B   Qty: 25 wafers\n"
    "Line | Operation | Runs after | Time | Basis | Setpoint | Tol\n"
    "1 | Oxide Etch | Photoresist Coat | 4 min | per wafer | 22 C | +/-3 C\n"
    "2 | Resist Strip | Oxide Etch | 30 min | per lot | 120 C | +/-5 C\n"
    "3 | Photoresist Coat | START | 2 min | per wafer | 90 C | +/-2 C\n"
)

FACTS = {
    "work_order_no": "WO-48213",
    "lot_id": "LT-7731-B",
    "wafer_count": 25,
    "operations": [
        {"name": "Oxide Etch", "after": "Photoresist Coat", "mode": "per_wafer", "minutes": 4, "setpoint_c": 22, "tolerance_c": 3},
        {"name": "Resist Strip", "after": "Oxide Etch", "mode": "batch", "minutes": 30, "setpoint_c": 120, "tolerance_c": 5},
        {"name": "Photoresist Coat", "after": "START", "mode": "per_wafer", "minutes": 2, "setpoint_c": 90, "tolerance_c": 2},
    ],
}

EXPECTED = {
    "work_order_no": "WO-48213",
    "lot_id": "LT-7731-B",
    "operations": [
        {"name": "Oxide Etch", "run_order": 2, "total_minutes": 100, "temp_low_c": 19.0, "temp_high_c": 25.0},
        {"name": "Resist Strip", "run_order": 3, "total_minutes": 30, "temp_low_c": 115.0, "temp_high_c": 125.0},
        {"name": "Photoresist Coat", "run_order": 1, "total_minutes": 50, "temp_low_c": 88.0, "temp_high_c": 92.0},
    ],
    "total_process_minutes": 180,
}

CASE = {"input": INPUT, "expected": EXPECTED}


class TestS1410(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_integers_written_plain_pass(self):
        out = copy.deepcopy(EXPECTED)
        out["operations"][0]["temp_low_c"] = 19
        self.assertEqual(check.check_grade(CASE, json.dumps(out)), [])

    def test_wrong_run_order_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["operations"][0]["run_order"] = 1
        bad["operations"][2]["run_order"] = 2
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["operations"][0]["total_minutes"] = 4
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["lot_id"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["work_order_no"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["total_process_minutes"] = "180"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad2 = copy.deepcopy(EXPECTED)
        bad2["operations"][1]["run_order"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad2)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["operations"][2]["temp_high_c"] = 92.1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad2 = copy.deepcopy(EXPECTED)
        bad2["operations"][0]["name"] = "Oxide Etcc"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad2)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_reordered_operations_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad["operations"].reverse()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
