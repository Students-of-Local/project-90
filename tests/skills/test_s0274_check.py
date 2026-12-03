import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0274" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")
check_grade = CHECK.check_grade

FACTS = {
    "valid_min": 10,
    "valid_max": 200,
    "missing_code": -999,
    "adjustment_factor": 1.1,
    "populations": {"north": 1200, "south": 800, "east": 500},
    "records": [
        {"record_id": "HS-001", "group": "north", "value": 50},
        {"record_id": "HS-002", "group": "south", "value": 120},
        {"record_id": "HS-003", "group": "north", "value": -999},
        {"record_id": "HS-004", "group": "east", "value": 80},
        {"record_id": "HS-005", "group": "south", "value": 300},
        {"record_id": "HS-006", "group": "north", "value": 70},
        {"record_id": "HS-004", "group": "east", "value": 90},
        {"record_id": "HS-007", "group": "south", "value": 100},
    ],
}
INPUT = "Harbor Supply Co survey. " + " ".join(r["record_id"] for r in FACTS["records"])


def make_case():
    return {"input": INPUT, "expected": ANS.answer(FACTS)}


class TestS0274(unittest.TestCase):
    def test_answer_values(self):
        a = ANS.answer(FACTS)
        self.assertEqual([r["status"] for r in a["records"]],
                         ["ok", "ok", "missing", "ok", "out_of_range", "ok", "duplicate", "ok"])
        self.assertEqual([r["sort_position"] for r in a["records"]], [1, 4, 2, 7, 5, 3, 8, 6])
        self.assertEqual(a["groups"][0]["weighted_total"], 79200.0)
        self.assertEqual(a["weighted_mean"], 88.0)
        self.assertEqual(a["flagged_count"], 3)

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(check_grade(case, "```json\n" + json.dumps(case["expected"]) + "\n```"), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        self.assertTrue(check_grade(case, ""))
        self.assertTrue(check_grade(case, json.dumps(good) + " extra"))
        bad = copy.deepcopy(good)
        del bad["weighted_mean"]
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["records"][0]["record_id"] = "x"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["records"][4]["status"] = "missing"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["groups"][1]["weighted_total"] = 96800.01
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["weighted_mean"] = "88.0"
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["flagged_count"] = True
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["records"][1]["sort_position"] = 5
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(good)
        bad["records"][0]["weight"] = 600.0001
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_second_example_edges(self):
        facts = {
            "valid_min": 0, "valid_max": 60.5, "missing_code": -1, "adjustment_factor": 0.85,
            "populations": {"north": 3000, "south": 2400, "east": 900},
            "records": [
                {"record_id": "k7-A", "group": "east", "value": 12.5},
                {"record_id": "k7-B", "group": "east", "value": 61},
                {"record_id": "k7-C", "group": "north", "value": 33.2},
                {"record_id": "k7-D", "group": "north", "value": -1},
                {"record_id": "k7-E", "group": "north", "value": 60.5},
            ],
        }
        a = ANS.answer(facts)
        self.assertEqual(a["records"][4]["status"], "ok")
        self.assertEqual(a["groups"][1]["valid_count"], 0)
        self.assertEqual(a["groups"][1]["weight"], 0.0)
        case = {"input": "k7-A k7-B k7-C k7-D k7-E", "expected": a}
        self.assertEqual(check_grade(case, json.dumps(a)), [])


if __name__ == "__main__":
    unittest.main()
