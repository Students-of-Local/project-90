import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0071" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "site": "Cedar Ridge Wind Farm",
    "labor_rate_per_hour": 95,
    "repair_contingency_percent": 12,
    "items": [
        {"work_order": "WO-3101", "category": "preventive_maintenance", "units": 8, "hours_per_unit": 3.5, "parts_per_unit": 140},
        {"work_order": "WO-3102", "category": "repair", "units": 2, "hours_per_unit": 14, "parts_per_unit": 1850},
        {"work_order": "WO-3103", "category": "operations", "units": 1, "hours_per_unit": 40, "parts_per_unit": 600},
    ],
}
DOC = (
    "Cedar Ridge Wind Farm - Q3 work order packet\n"
    "Rates: technician labor $95.00 per hour. Repair jobs carry a 12% contingency.\n"
    "WO-3101 | Preventive maintenance: gearbox oil sampling | 8 turbines | 3.5 h each | parts $140 each\n"
    "WO-3102 | Repair: blade leading-edge repair | 2 turbines | 14 h each | parts $1,850 each\n"
    "WO-3103 | Site monitoring and road grading | 1 job | 40 h | parts $600\n"
)
EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": DOC, "expected": EXPECTED}


class TestS0071(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["repair_total"], 7123.2)
        self.assertEqual(EXPECTED["preventive_maintenance_total"], 3780.0)
        self.assertEqual(EXPECTED["operations_total"], 4400.0)
        self.assertEqual(EXPECTED["grand_total"], 15303.2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(DOC, json.dumps(EXPECTED)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_fenced(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_dropped_field(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["repair_total"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_site_x(self):
        bad = copy.deepcopy(EXPECTED)
        bad["site"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(EXPECTED)
        bad["grand_total"] = "15303.20"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_contingency(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][1]["estimated_cost"] = 6360.0
        bad["repair_total"] = 6360.0
        bad["grand_total"] = 14540.0
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_digit_change(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][0]["estimated_cost"] = 3780.01
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_total_runtime(self):
        bad = copy.deepcopy(EXPECTED)
        bad["grand_total"] += 1
        self.assertTrue(check.check_runtime(DOC, json.dumps(bad)))

    def test_wrong_category(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][2]["category"] = "repair"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_work_order(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][0]["work_order"] = "WO-3109"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_extra_key(self):
        bad = copy.deepcopy(EXPECTED)
        bad["note"] = "ok"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
