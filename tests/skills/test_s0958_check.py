import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0958" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0958_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "store_name": "Harbor Supply Co",
    "items": [
        {"sku": "A100", "opening_on_hand": 40, "reorder_point": 10},
        {"sku": "B200", "opening_on_hand": 12, "reorder_point": 12},
        {"sku": "C300", "opening_on_hand": 2, "reorder_point": 3},
    ],
    "entries": [
        {"doc_no": "RCV-3001", "counterparty": "Delta Wholesale", "doc_kind": "purchase", "status": "posted", "sku": "A100", "qty": 20, "unit_amount": 4.5},
        {"doc_no": "POS-5120", "counterparty": "Register 2", "doc_kind": "sale", "status": "posted", "sku": "B200", "qty": 3, "unit_amount": 9.99},
        {"doc_no": "REQ-0777", "counterparty": "Housewares Dept", "doc_kind": "requisition", "status": "posted", "sku": "A100", "qty": 5, "unit_amount": 4.5},
        {"doc_no": "POS-5121", "counterparty": "Register 1", "doc_kind": "sale", "status": "void", "sku": "A100", "qty": 2, "unit_amount": 7.25},
        {"doc_no": "POS-5122", "counterparty": "Register 1", "doc_kind": "sale", "status": "posted", "sku": "C300", "qty": 4, "unit_amount": 15.25},
    ],
}

INPUT = """Harbor Supply Co - Daily Stock Record, 14 Mar
OPENING STOCK (sku / on hand / reorder at)
A100 | 40 | 10
B200 | 12 | 12
C300 | 2 | 3
DOCUMENTS
RCV-3001 | received from Delta Wholesale | A100 | qty 20 | cost 4.50
POS-5120 | register sale, Register 2 | B200 | qty 3 | price 9.99
REQ-0777 | stock requisition, Housewares Dept | A100 | qty 5 | cost 4.50
POS-5121 | register sale, Register 1 | A100 | qty 2 | price 7.25 | VOID
POS-5122 | register sale, Register 1 | C300 | qty 4 | price 15.25
"""


class S0958Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["purchases_total"], 90.0)
        self.assertEqual(e["sales_total"], 29.97 + 61.0)
        self.assertEqual(e["requisitions_total"], 22.5)
        self.assertEqual(e["void_count"], 1)
        flags = [r["stock_flag"] for r in e["closing_stock"]]
        self.assertEqual(flags, ["ok", "reorder", "short"])
        self.assertEqual(e["closing_stock"][2]["closing_on_hand"], -2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_float_for_int_whole(self):
        d = json.loads(self.good)
        d["void_count"] = 1.0
        d["closing_stock"][0]["closing_on_hand"] = 55.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        d = json.loads(self.good)
        del d["void_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x(self):
        d = json.loads(self.good)
        d["store"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_type_change(self):
        d = json.loads(self.good)
        d["void_count"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["sales_total"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change(self):
        d = json.loads(self.good)
        d["entries"][1]["amount"] = 29.98
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["entries"][0]["doc_no"] = "RCV-3002"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["closing_stock"][0]["closing_on_hand"] = 56
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_void_posted_as_sale(self):
        d = json.loads(self.good)
        d["entries"][3]["record_type"] = "sale"
        d["entries"][3]["amount"] = 14.5
        d["sales_total"] = round(d["sales_total"] + 14.5, 2)
        d["void_count"] = 0
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_requisition_as_sale(self):
        d = json.loads(self.good)
        d["entries"][2]["record_type"] = "sale"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_flag(self):
        d = json.loads(self.good)
        d["closing_stock"][1]["stock_flag"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_runtime_total_mismatch(self):
        d = json.loads(self.good)
        d["purchases_total"] = 80.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))

    def test_runtime_name_not_in_input(self):
        d = json.loads(self.good)
        d["entries"][0]["counterparty"] = "delta wholesale"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))

    def test_reordered_entries(self):
        d = json.loads(self.good)
        d["entries"][0], d["entries"][1] = d["entries"][1], d["entries"][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_thousands_facts(self):
        facts = {
            "store_name": "Maple Street Hardware",
            "items": [{"sku": "D410", "opening_on_hand": 1200, "reorder_point": 200}],
            "entries": [
                {"doc_no": "REQ-1102", "counterparty": "Receiving Dock", "doc_kind": "requisition", "status": "posted", "sku": "D410", "qty": 1000, "unit_amount": 0.35},
                {"doc_no": "RCV-2290", "counterparty": "North Fastener Ltd", "doc_kind": "purchase", "status": "posted", "sku": "D410", "qty": 300, "unit_amount": 0.31},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["closing_stock"][0]["closing_on_hand"], 500)
        self.assertEqual(out["requisitions_total"], 350.0)
        self.assertEqual(out["purchases_total"], 93.0)
        self.assertEqual(out["sales_total"], 0.0)


if __name__ == "__main__":
    unittest.main()
