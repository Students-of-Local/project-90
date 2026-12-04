import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0938" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

INPUT = (
    "HARBOR LANE FUNERAL HOME\nACCOUNT STATEMENT - Delacroix Family\n"
    "SV-101 Professional services charge $2,400\n"
    "SV-102 18ga steel casket charge $1,850\n"
    "CA-103 Death certificates cash advance $75\n"
    "PM-201 Deposit received 03/02 payment received $1,500\n"
    "CR-301 Hardship discount discount $200\n\n"
    "STOCK COUNT - supplier: Harbor Supply Co\n"
    "Oak Casket Model 7 1 2 5 $1,200\n"
    "Cloth-Covered Casket 4 2 4 $640\n"
    "Bronze Urn 2 2 6 $95\n"
)

FACTS = {
    "account_holder": "Delacroix Family",
    "entries": [
        {"entry_ref": "SV-101", "entry_type": "charge", "amount": 2400},
        {"entry_ref": "SV-102", "entry_type": "charge", "amount": 1850},
        {"entry_ref": "CA-103", "entry_type": "charge", "amount": 75},
        {"entry_ref": "PM-201", "entry_type": "payment", "amount": 1500},
        {"entry_ref": "CR-301", "entry_type": "credit", "amount": 200},
    ],
    "inventory": [
        {"item_name": "Oak Casket Model 7", "on_hand": 1, "reorder_point": 2, "par_level": 5, "unit_cost": 1200},
        {"item_name": "Cloth-Covered Casket", "on_hand": 4, "reorder_point": 2, "par_level": 4, "unit_cost": 640},
        {"item_name": "Bronze Urn", "on_hand": 2, "reorder_point": 2, "par_level": 6, "unit_cost": 95},
    ],
}


class TestS0938(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def out(self, obj):
        return json.dumps(obj)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["balance"], 2625)
        self.assertEqual(e["account_status"], "balance_due")
        self.assertEqual(e["total_order_cost"], 5180)
        self.assertEqual([o["decision"] for o in e["orders"]], ["order", "hold", "order"])
        self.assertEqual(e["ledger"][-1]["running_balance"], 2625)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.out(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, self.out(self.expected)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.out(self.expected) + "\n```"), [])

    def test_float_whole_number_passes(self):
        bad = json.loads(self.out(self.expected))
        bad["balance"] = 2625.0
        self.assertEqual(check.check_grade(self.case, self.out(bad)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.out(self.expected) + " extra"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.out(self.expected))
        del bad["total_order_cost"]
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_first_text_field_x_fails(self):
        bad = json.loads(self.out(self.expected))
        bad["account_holder"] = "x"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.out(self.expected))
        bad["balance"] = "2625"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = json.loads(self.out(self.expected))
        bad["orders"][0]["order_qty"] = True
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(self.out(self.expected))
        bad["account_holder"] = "Delacroix Familt"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = json.loads(self.out(self.expected))
        bad["ledger"][1]["entry_ref"] = "SV-103"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_wrong_running_balance_fix(self):
        bad = json.loads(self.out(self.expected))
        bad["ledger"][3]["running_balance"] = 5825
        fixes = check.check_runtime(INPUT, self.out(bad))
        self.assertTrue(any("running_balance should be 2825" in f for f in fixes))

    def test_equal_counts_as_order(self):
        bad = json.loads(self.out(self.expected))
        bad["orders"][2] = {"item_name": "Bronze Urn", "decision": "hold", "order_qty": 0, "line_cost": 0}
        bad["total_order_cost"] = 4800
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_overpaid_and_paid_in_full(self):
        facts = {
            "account_holder": "Nguyen Family",
            "entries": [
                {"entry_ref": "A1", "entry_type": "charge", "amount": 1000},
                {"entry_ref": "A2", "entry_type": "payment", "amount": 1000},
            ],
            "inventory": [
                {"item_name": "Pine Casket", "on_hand": 9, "reorder_point": 3, "par_level": 10, "unit_cost": 500},
            ],
        }
        ans = answer_mod.answer(facts)
        self.assertEqual(ans["account_status"], "paid_in_full")
        self.assertEqual(ans["orders"][0]["decision"], "hold")
        facts["entries"].append({"entry_ref": "A3", "entry_type": "credit", "amount": 50})
        ans = answer_mod.answer(facts)
        self.assertEqual(ans["account_status"], "overpaid")
        self.assertEqual(ans["balance"], -50)
        text = "Nguyen Family A1 A2 A3 Pine Casket"
        self.assertEqual(check.check_grade({"input": text, "expected": ans}, json.dumps(ans)), [])


if __name__ == "__main__":
    unittest.main()
