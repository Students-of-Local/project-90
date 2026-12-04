import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0162" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "importer": "Harbor Supply Co",
    "shipment_ref": "SH-20418",
    "exporter": "Lianxing Fasteners Ltd",
    "carrier": "Nordsea Lines",
    "mode": "sea",
    "goods_category": "general",
    "preference_claim": "claimed",
    "received_documents": [
        {"doc_type": "commercial_invoice", "reference": "INV-77031", "condition": "complete"},
        {"doc_type": "packing_list", "reference": "PL-77031", "condition": "defective"},
        {"doc_type": "bill_of_lading", "reference": "NSL4402917", "condition": "complete"},
        {"doc_type": "pro_forma_invoice", "reference": "PF-9920", "condition": "complete"},
    ],
}

INPUT = (
    "SHIPMENT INTAKE - File SH-20418. Importer of record: Harbor Supply Co. "
    "Supplier: Lianxing Fasteners Ltd. Carrier: Nordsea Lines (ocean freight). "
    "Goods: hardware. Entry: preferential tariff claimed.\n"
    "1. Commercial invoice INV-77031 - checked OK\n2. Packing list PL-77031 - unsigned\n"
    "3. Ocean bill of lading NSL4402917 - verified\n4. Pro forma invoice PF-9920 - verified\n"
)


def make_case(facts=FACTS, text=INPUT):
    return {"input": text, "expected": ans.answer(facts)}


class TestAnswer(unittest.TestCase):
    def test_example_one(self):
        a = ans.answer(FACTS)
        self.assertEqual(a["compiled_documents"], ["commercial_invoice", "bill_of_lading"])
        self.assertEqual([r["document"] for r in a["requests"]], ["packing_list", "certificate_of_origin"])
        self.assertEqual([r["disposition"] for r in a["file_review"]], ["compile", "replace", "compile", "set_aside"])
        self.assertFalse(a["ready_to_file"])

    def test_duplicate_good_copy_wins(self):
        f = dict(FACTS, mode="air", goods_category="food_product", preference_claim="not_claimed")
        f["received_documents"] = [
            {"doc_type": "commercial_invoice", "reference": "CI-1", "condition": "defective"},
            {"doc_type": "commercial_invoice", "reference": "CI-1-R", "condition": "complete"},
            {"doc_type": "packing_list", "reference": "PL-1", "condition": "complete"},
            {"doc_type": "air_waybill", "reference": "176-1", "condition": "complete"},
            {"doc_type": "health_certificate", "reference": "HC-1", "condition": "complete"},
            {"doc_type": "bill_of_lading", "reference": "BL-9", "condition": "complete"},
        ]
        a = ans.answer(f)
        self.assertEqual([r["disposition"] for r in a["file_review"]],
                         ["set_aside", "compile", "compile", "compile", "compile", "set_aside"])
        self.assertTrue(a["ready_to_file"])
        self.assertEqual(a["request_count"], 0)

    def test_truck_steel_carrier_request(self):
        f = dict(FACTS, mode="truck", goods_category="steel_product")
        f["received_documents"] = [{"doc_type": "truck_manifest", "reference": "CCD-8", "condition": "defective"}]
        a = ans.answer(f)
        self.assertEqual(a["requests"][2], {"document": "truck_manifest", "send_to": "carrier", "reason": "defective"})
        self.assertEqual(a["required_documents"][-1], "mill_certificate")


class TestChecker(unittest.TestCase):
    def setUp(self):
        self.case = make_case()
        self.good = json.dumps(self.case["expected"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(self.case["input"], self.good), [])

    def test_float_whole_count_passes(self):
        d = json.loads(self.good)
        d["compiled_count"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        d = json.loads(self.good)
        del d["requests"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x(self):
        d = json.loads(self.good)
        d["shipment_ref"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type_count(self):
        d = json.loads(self.good)
        d["compiled_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type_bool(self):
        d = json.loads(self.good)
        d["ready_to_file"] = "false"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change(self):
        d = json.loads(self.good)
        d["file_review"][0]["reference"] = "INV-77032"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["importer"] = "Harbor Supply Cp"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_disposition(self):
        d = json.loads(self.good)
        d["file_review"][1]["disposition"] = "compile"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_missed_certificate_of_origin(self):
        d = json.loads(self.good)
        d["required_documents"].remove("certificate_of_origin")
        d["requests"] = d["requests"][:1]
        d["request_count"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_recipient(self):
        d = json.loads(self.good)
        d["requests"][0]["send_to"] = "carrier"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_inconsistent_counts_runtime(self):
        d = json.loads(self.good)
        d["request_count"] = 5
        self.assertTrue(check.check_runtime(self.case["input"], json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
