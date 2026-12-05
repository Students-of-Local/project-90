import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1074" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")

FACTS = {
    "form_batch": "ITF-2291",
    "items": [
        {"item_code": "BRG-204", "unit_cost": 4.5, "reorder_point": 20},
        {"item_code": "SHF-310", "unit_cost": 12.0, "reorder_point": 10},
    ],
    "locations": [
        {"location": "Dock Store", "account_class": "raw_materials"},
        {"location": "Annex Rack", "account_class": "raw_materials"},
        {"location": "Line 2 Cell", "account_class": "work_in_process"},
        {"location": "Packing Cage", "account_class": "finished_goods"},
    ],
    "balances": [
        {"item_code": "BRG-204", "location": "Dock Store", "on_hand": 100},
        {"item_code": "BRG-204", "location": "Line 2 Cell", "on_hand": 15},
        {"item_code": "SHF-310", "location": "Line 2 Cell", "on_hand": 8},
    ],
    "movements": [
        {"move_ref": "T-01", "item_code": "BRG-204", "from_location": "Dock Store", "to_location": "Line 2 Cell", "qty": 60},
        {"move_ref": "T-02", "item_code": "SHF-310", "from_location": "Line 2 Cell", "to_location": "Packing Cage", "qty": 12},
        {"move_ref": "T-03", "item_code": "BRG-204", "from_location": "Dock Store", "to_location": "Line 2 Cell", "qty": 30},
        {"move_ref": "T-04", "item_code": "SHF-310", "from_location": "Line 2 Cell", "to_location": "Packing Cage", "qty": 5},
        {"move_ref": "T-05", "item_code": "BRG-204", "from_location": "Dock Store", "to_location": "Annex Rack", "qty": 10},
    ],
}

TEXT = (
    "STOCK TRANSFER SHEET   Batch ITF-2291\n"
    "Locations: Dock Store (Raw Materials); Annex Rack (RM); Line 2 Cell (WIP); Packing Cage (Finished Goods)\n"
    "Item master: BRG-204 $4.50 reorder 20 | SHF-310 $12.00 reorder 10\n"
    "T-01 BRG-204 Dock Store -> Line 2 Cell 60; T-02 SHF-310 Line 2 Cell -> Packing Cage 12; "
    "T-03 BRG-204 Dock Store -> Line 2 Cell 30; T-04 SHF-310 Line 2 Cell -> Packing Cage 5; "
    "T-05 BRG-204 Dock Store -> Annex Rack 10\n"
)


class S1074Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["held_count"], 1)
        self.assertAlmostEqual(e["total_posted_value"], 510.0)
        self.assertEqual(e["movements"][1]["status"], "held_short_stock")
        self.assertEqual(e["movements"][4]["status"], "posted")
        self.assertEqual(e["movements"][4]["entry_type"], "location_change_only")
        self.assertEqual(e["movements"][2]["low_stock_alert"], "yes")

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(TEXT, self.good), [])

    def test_whole_float_for_integer_passes(self):
        d = copy.deepcopy(self.expected)
        d["held_count"] = 1.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(d)), [])

    def test_dropped_field(self):
        d = copy.deepcopy(self.expected)
        del d["movements"][0]["status"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        del d["held_count"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_first_text_field_x(self):
        d = copy.deepcopy(self.expected)
        d["form_batch"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_wrong_types(self):
        d = copy.deepcopy(self.expected)
        d["held_count"] = "1"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["movements"][0]["qty_posted"] = True
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_wrong_balance(self):
        d = copy.deepcopy(self.expected)
        d["movements"][2]["source_balance_after"] = 11
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_held_marked_posted(self):
        d = copy.deepcopy(self.expected)
        ln = d["movements"][1]
        ln["status"] = "posted"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_value_change(self):
        d = copy.deepcopy(self.expected)
        d["movements"][0]["transfer_value"] = 270.01
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))

    def test_one_character_change(self):
        bad = self.good.replace("BRG-204", "BRG-205", 1)
        self.assertTrue(CHECK.check_grade(self.case, bad))

    def test_junk_and_empty(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " junk"))
        self.assertTrue(CHECK.check_grade(self.case, ""))
        self.assertTrue(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_second_example_runs(self):
        facts = {
            "form_batch": "ITF-3307",
            "items": [{"item_code": "VLV-88", "unit_cost": 31.25, "reorder_point": 6}],
            "locations": [
                {"location": "Harbor Supply Co Bay", "account_class": "finished_goods"},
                {"location": "Repair Shop", "account_class": "work_in_process"},
            ],
            "balances": [{"item_code": "VLV-88", "location": "Harbor Supply Co Bay", "on_hand": 9}],
            "movements": [{"move_ref": "M-7", "item_code": "VLV-88", "from_location": "Harbor Supply Co Bay", "to_location": "Repair Shop", "qty": 4}],
        }
        out = ANSWER.answer(facts)
        self.assertAlmostEqual(out["total_posted_value"], 125.0)
        self.assertEqual(out["movements"][0]["low_stock_alert"], "yes")
        self.assertEqual(out["movements"][0]["debit_account"], "work_in_process")


if __name__ == "__main__":
    unittest.main()
