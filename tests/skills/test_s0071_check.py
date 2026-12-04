import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0071" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "site_name": "Harbor Ridge Wind Farm",
    "rate_preventive": 120,
    "rate_repair": 180,
    "rate_operations": 90,
    "orders": [
        {"order_id": "WO-2101", "category": "preventive", "labor_hours": 8, "parts_cost": 1250, "equipment_cost": 0},
        {"order_id": "WO-2102", "category": "repair", "labor_hours": 12.5, "parts_cost": 14300, "equipment_cost": 6500},
        {"order_id": "WO-2103", "category": "operations", "labor_hours": 6, "parts_cost": 0, "equipment_cost": 400},
        {"order_id": "WO-2104", "category": "preventive", "labor_hours": 4.5, "parts_cost": 380, "equipment_cost": 0},
    ],
}
INPUT = (
    "Harbor Ridge Wind Farm - Q3 packet\n"
    "Labor rates per hour: Preventive maintenance $120 | Repair $180 | Operations $90\n"
    "WO-2101 | T-04 | Preventive maintenance | 8 h | parts $1,250 | equipment -\n"
    "WO-2102 | T-11 | Corrective repair | 12.5 h | parts $14,300 | crane $6,500\n"
    "WO-2103 | Site | Site operations | 6 h | parts $0 | lift $400\n"
    "WO-2104 | T-07 | Scheduled service (PM) | 4.5 h | parts $380 | equipment $0\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0071(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["preventive_total"], 3130)
        self.assertEqual(EXPECTED["repair_total"], 23050)
        self.assertEqual(EXPECTED["operations_total"], 940)
        self.assertEqual(EXPECTED["grand_total"], 27120)

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(chk.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(chk.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_junk_fails(self):
        self.assertTrue(chk.check_grade(CASE, json.dumps(EXPECTED) + " extra"))

    def test_dropped_field_fails(self):
        bad = dict(EXPECTED)
        del bad["grand_total"]
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["site_name"] = "x"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["repair_total"] = "23050"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["repair_total"] = True
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["orders"][1]["cost"] = 23051
        bad["repair_total"] = 23051
        bad["grand_total"] = 27121
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_category_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["orders"][3]["category"] = "repair"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_total_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["grand_total"] = 27000
        self.assertTrue(chk.check_runtime(INPUT, json.dumps(bad)))

    def test_order_swap_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["orders"][0], bad["orders"][1] = bad["orders"][1], bad["orders"][0]
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_order_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["orders"].pop()
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_dropped_digit_in_id_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["orders"][0]["order_id"] = "WO-2102"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
