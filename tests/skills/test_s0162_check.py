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
answer_mod = _load("answer")

FACTS = {
    "shipment_ref": "SH-48213",
    "importer": "Harbor Supply Co",
    "transport_mode": "ocean",
    "claims_preference": "yes",
    "documents": [
        {"doc_type": "commercial_invoice", "status": "received"},
        {"doc_type": "packing_list", "status": "not_received"},
        {"doc_type": "certificate_of_origin", "status": "data_only"},
        {"doc_type": "bill_of_lading", "status": "received"},
        {"doc_type": "air_waybill", "status": "not_received"},
        {"doc_type": "power_of_attorney", "status": "not_received"},
        {"doc_type": "importer_security_filing", "status": "not_received"},
    ],
}
INPUT = (
    "BROKER FILE NOTE - entry intake\nShipment: SH-48213    Importer: Harbor Supply Co\n"
    "Moved by sea freight. Duty: preferential rate claimed.\nDocument log\n"
    "- Customs invoice: received\n- Packing List: not received\n- Certificate of Origin: data only\n"
    "- Bill of Lading: received\n- Air Waybill: not received\n- Power of Attorney: missing\n- ISF: not received\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        acts = [d["action"] for d in e["documents"]]
        self.assertEqual(acts, ["on_file", "request", "compile", "on_file", "not_required", "request", "request"])
        self.assertEqual(e["open_items"], 4)
        self.assertEqual(e["documents"][1]["request_from"], "seller")
        self.assertEqual(e["documents"][6]["request_from"], "importer")

    def test_truck_case(self):
        f = {
            "shipment_ref": "FILE-7740", "importer": "Maple Ridge Trading Ltd",
            "transport_mode": "truck", "claims_preference": "no",
            "documents": [
                {"doc_type": "truck_manifest", "status": "data_only"},
                {"doc_type": "certificate_of_origin", "status": "not_received"},
                {"doc_type": "importer_security_filing", "status": "received"},
            ],
        }
        e = answer_mod.answer(f)
        self.assertEqual([d["action"] for d in e["documents"]], ["compile", "not_required", "not_required"])
        self.assertEqual(e["open_items"], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        bad = dict(self.expected)
        del bad["open_items"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = dict(self.expected)
        bad["shipment_ref"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = dict(self.expected)
        bad["open_items"] = str(bad["open_items"])
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["open_items"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = json.loads(self.good)
        bad["importer"] = "Harbor Supply Cc"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_action_fails(self):
        bad = json.loads(self.good)
        bad["documents"][1]["action"] = "compile"
        bad["documents"][1]["request_from"] = "none"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_party_runtime(self):
        bad = json.loads(self.good)
        bad["documents"][1]["request_from"] = "carrier"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_wrong_count(self):
        bad = json.loads(self.good)
        bad["open_items"] = 5
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_doc(self):
        bad = json.loads(self.good)
        bad["documents"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
