import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0274" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = """CODEBOOK Household Energy Survey
Valid range: 100 to 900. Missing code: -99. Unit factor: 0.5
Weights: CST 1.2, INL 0.8, HLD 1.5
RAW FILE (id, group, value)
HH-201,INL,400
HH-202,CST,-99
HH-203,HLD,520
HH-201,INL,410
HH-204,CST,1500
HH-205,CST,300
"""

FACTS = {
    "missing_code": -99,
    "range_min": 100,
    "range_max": 900,
    "unit_factor": 0.5,
    "weights": {"coastal": 1.2, "inland": 0.8, "highland": 1.5},
    "records": [
        {"id": "HH-201", "group": "Inland", "raw_value": 400},
        {"id": "HH-202", "group": "Coastal", "raw_value": -99},
        {"id": "HH-203", "group": "Highland", "raw_value": 520},
        {"id": "HH-201", "group": "Inland", "raw_value": 410},
        {"id": "HH-204", "group": "Coastal", "raw_value": 1500},
        {"id": "HH-205", "group": "Coastal", "raw_value": 300},
    ],
}

EXPECTED = {
    "records": [
        {"id": "HH-201", "group": "Inland", "sort_rank": 4, "status": "ok", "adjusted_value": 200.0, "weighted_value": 160.0},
        {"id": "HH-202", "group": "Coastal", "sort_rank": 1, "status": "missing", "adjusted_value": 0.0, "weighted_value": 0.0},
        {"id": "HH-203", "group": "Highland", "sort_rank": 6, "status": "ok", "adjusted_value": 260.0, "weighted_value": 390.0},
        {"id": "HH-201", "group": "Inland", "sort_rank": 5, "status": "duplicate", "adjusted_value": 0.0, "weighted_value": 0.0},
        {"id": "HH-204", "group": "Coastal", "sort_rank": 2, "status": "out_of_range", "adjusted_value": 0.0, "weighted_value": 0.0},
        {"id": "HH-205", "group": "Coastal", "sort_rank": 3, "status": "ok", "adjusted_value": 150.0, "weighted_value": 180.0},
    ],
    "valid_count": 3,
    "weighted_mean": 208.57,
}

CASE = {"input": INPUT, "expected": EXPECTED}


class S0274Test(unittest.TestCase):
    def test_answer_matches_expected(self):
        got = ans.answer(FACTS)
        self.assertEqual(json.loads(json.dumps(got)), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        out = "```json" + json.dumps(EXPECTED) + "```"
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + "x"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["valid_count"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["records"][0]["id"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["valid_count"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_digit_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["weighted_mean"] = 208.58
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["records"][3]["status"] = "ok"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_row_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["records"] = bad["records"][:-1]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_rank_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["records"][0]["sort_rank"] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_first_occurrence_duplicate(self):
        bad = copy.deepcopy(EXPECTED)
        bad["records"][0]["status"] = "duplicate"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
