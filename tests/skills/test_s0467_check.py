import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0467" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project_name": "Larkfield Annex",
    "drawing_number": "E-114",
    "circuits": [
        {"circuit_id": "C-1", "breaker_amps": 20, "wire_awg": "12", "load_amps": 14.0},
        {"circuit_id": "C-2", "breaker_amps": 30, "wire_awg": "12", "load_amps": 22.0},
        {"circuit_id": "C-3", "breaker_amps": 20, "wire_awg": "12", "load_amps": 17.5},
        {"circuit_id": "C-4", "breaker_amps": 20, "wire_awg": "10", "load_amps": 16.0},
    ],
    "estimate_lines": [
        {"item": "Duplex Receptacle 20A", "drawing_count": 12, "estimate_qty": 12, "unit_cost": 18.5, "stated_amount": 222.0},
        {"item": "LED Troffer 2x4", "drawing_count": 8, "estimate_qty": 6, "unit_cost": 86.25, "stated_amount": 517.5},
        {"item": "Conduit EMT 3/4 in", "drawing_count": 40, "estimate_qty": 40, "unit_cost": 2.1, "stated_amount": 94.0},
    ],
    "stated_total": 833.5,
}

INPUT = (
    "Project Larkfield Annex  Sheet E-114\n"
    "Circuit schedule: C-1 20 A 12 AWG 14.0 A; C-2 30 A 12 AWG 22 A; C-3 20 A #12 17.5 A; C-4 20 A 10 AWG 16 A\n"
    "Estimate: Duplex Receptacle 20A 12/12 $18.50 $222.00; LED Troffer 2x4 8/6 $86.25 $517.50; "
    "Conduit EMT 3/4 in 40/40 $2.10 $94.00. Total $833.50"
)


class TestS0467(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([r["finding"] for r in e["circuit_reviews"]],
                         ["conforms", "wire_too_small_for_breaker", "load_over_80_percent", "conforms"])
        self.assertEqual(e["corrected_total"], 996.0)
        self.assertEqual(e["stated_total_check"], "total_foots")
        self.assertEqual(e["overall"], "return_for_correction")
        self.assertEqual(e["estimate_reviews"][2]["amount_check"], "amount_wrong")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_fence_fails(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field_fails(self):
        for k in list(self.expected):
            bad = dict(self.expected)
            del bad[k]
            self.assertTrue(check.check_grade(self.case, json.dumps(bad)), k)

    def test_wrong_enum_fails(self):
        bad = json.loads(self.good)
        bad["circuit_reviews"][1]["finding"] = "conforms"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_number_change_fails(self):
        bad = json.loads(self.good)
        bad["estimate_reviews"][1]["corrected_amount"] = 690.01
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["corrected_total"] = 996.01
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["corrected_total"] = "996.00"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["overall"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_change_fails(self):
        bad = json.loads(self.good)
        bad["drawing_number"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["estimate_reviews"][0]["item"] = "Duplex Receptacle 20a"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_order_or_length_fails(self):
        bad = json.loads(self.good)
        bad["circuit_reviews"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["estimate_reviews"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_approve_case(self):
        facts = {
            "project_name": "Harbor Supply Co Warehouse",
            "drawing_number": "E-302",
            "circuits": [{"circuit_id": "P1-3", "breaker_amps": 15, "wire_awg": "14", "load_amps": 12.0}],
            "estimate_lines": [{"item": "Wall Switch Single Pole", "drawing_count": 10, "estimate_qty": 10,
                                "unit_cost": 9.75, "stated_amount": 97.5}],
            "stated_total": 97.5,
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["overall"], "approve")
        text = "E-302 P1-3 Wall Switch Single Pole"
        case = {"input": text, "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
