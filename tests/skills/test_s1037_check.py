import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s1037" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = """RECORDS OFFICE - FILE REFRESH
Build the list for group: Billing. Sort: alphabetical by name.
MASTER LIST
D-101  Harbor Supply Co   Billing  $1,250.50
D-102  Amber Print Shop   Billing  300
D-103  Cobalt Freight     Payroll  980
D-104  Delta Tools        Billing  75.25
UPDATE BATCH
D-102  Amber Print Shop   Billing  410
D-105  Birch Hollow Ltd   Billing  99.99
D-103  Cobalt Freight     Payroll  1,000
"""

FACTS = {
    "target_group": "Billing",
    "sort_by": "name",
    "records": [
        {"source": "master", "record_id": "D-101", "name": "Harbor Supply Co", "group": "Billing", "amount": 1250.5},
        {"source": "master", "record_id": "D-102", "name": "Amber Print Shop", "group": "Billing", "amount": 300},
        {"source": "master", "record_id": "D-103", "name": "Cobalt Freight", "group": "Payroll", "amount": 980},
        {"source": "master", "record_id": "D-104", "name": "Delta Tools", "group": "Billing", "amount": 75.25},
        {"source": "update", "record_id": "D-102", "name": "Amber Print Shop", "group": "Billing", "amount": 410},
        {"source": "update", "record_id": "D-105", "name": "Birch Hollow Ltd", "group": "Billing", "amount": 99.99},
        {"source": "update", "record_id": "D-103", "name": "Cobalt Freight", "group": "Payroll", "amount": 1000},
    ],
}

EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


def out(obj):
    return json.dumps(obj)


class S1037Test(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["record_count"], 4)
        self.assertAlmostEqual(EXPECTED["total_amount"], 1835.74)
        self.assertEqual([r["status"] for r in EXPECTED["rows"]],
                         ["kept", "replaced", "skipped", "kept", "updated", "added", "skipped"])
        self.assertEqual([r["position"] for r in EXPECTED["rows"]], [4, 0, 0, 3, 1, 2, 0])

    def test_amount_sort(self):
        f = {"target_group": "Payroll", "sort_by": "amount_high_to_low", "records": [
            {"source": "master", "record_id": "P-7", "name": "Linden Office Park", "group": "Payroll", "amount": 233000},
            {"source": "master", "record_id": "P-8", "name": "Maple Court", "group": "Payroll", "amount": 18000.25},
            {"source": "update", "record_id": "P-9", "name": "Quarry Lane Depot", "group": "Payroll", "amount": 51000}]}
        a = ans.answer(f)
        self.assertEqual([r["position"] for r in a["rows"]], [1, 3, 2])
        self.assertAlmostEqual(a["total_amount"], 302000.25)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, out(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, out(EXPECTED)), [])

    def test_whole_float_int_ok(self):
        o = json.loads(out(EXPECTED))
        o["record_count"] = 4.0
        o["rows"][0]["position"] = 4.0
        self.assertEqual(check.check_grade(CASE, out(o)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(CASE, out(EXPECTED) + " extra"))

    def test_drop_key_fails(self):
        o = json.loads(out(EXPECTED))
        del o["total_amount"]
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_wrong_status_fails(self):
        o = json.loads(out(EXPECTED))
        o["rows"][4]["status"] = "added"
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_wrong_position_fails(self):
        o = json.loads(out(EXPECTED))
        o["rows"][4]["position"], o["rows"][5]["position"] = 2, 1
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_wrong_total_fails(self):
        o = json.loads(out(EXPECTED))
        o["total_amount"] = 1835.75
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_wrong_amount_fails(self):
        o = json.loads(out(EXPECTED))
        o["rows"][0]["final_amount"] = 1250.4
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_string_type_fails(self):
        o = json.loads(out(EXPECTED))
        o["record_count"] = "4"
        self.assertTrue(check.check_grade(CASE, out(o)))
        o = json.loads(out(EXPECTED))
        o["rows"][0]["position"] = True
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_first_text_x_fails(self):
        o = json.loads(out(EXPECTED))
        o["rows"][0]["record_id"] = "x"
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_dropped_row_fails(self):
        o = json.loads(out(EXPECTED))
        o["rows"].pop()
        self.assertTrue(check.check_grade(CASE, out(o)))

    def test_runtime_catches_bad_sum(self):
        o = json.loads(out(EXPECTED))
        o["total_amount"] = 1000
        self.assertTrue(any(x.startswith("FIX:") for x in check.check_runtime(INPUT, out(o))))


if __name__ == "__main__":
    unittest.main()
