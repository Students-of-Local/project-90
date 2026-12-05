import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1037" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "sort_order": "name_a_to_z",
    "retrieve_dept": "Sales",
    "master": [
        {"record_no": "R-101", "name": "Harbor Supply Co", "dept": "Sales", "amount": 1200.0},
        {"record_no": "R-102", "name": "Delta Print Works", "dept": "Accounting", "amount": 450.5},
        {"record_no": "R-103", "name": "Birch Lane Cafe", "dept": "Sales", "amount": 980.0},
        {"record_no": "R-104", "name": "Orion Freight", "dept": "Sales", "amount": 2100.0},
    ],
    "updates": [
        {"record_no": "R-103", "new_amount": 1010.0},
        {"record_no": "R-102", "new_amount": 500.0},
    ],
    "merge_file": [
        {"record_no": "R-104", "name": "Orion Freight", "dept": "Sales", "amount": 2100.0},
        {"record_no": "R-105", "name": "Alder Tools", "dept": "Sales", "amount": 300.0},
        {"record_no": "R-106", "name": "Quartz Dental", "dept": "Operations", "amount": 760.0},
    ],
}

INPUT = (
    "MASTER LIST\n"
    "R-101 | Harbor Supply Co | Sales | $1,200.00\n"
    "R-102 | Delta Print Works | Accounting | $450.50\n"
    "R-103 | Birch Lane Cafe | Sales | $980.00\n"
    "R-104 | Orion Freight | Sales | $2,100.00\n"
    "UPDATE MEMO\nR-103 corrected to $1,010.00\nR-102 corrected to $500.00\n"
    "MERGE FILE\n"
    "R-104 | Orion Freight | Sales | $2,100.00\n"
    "R-105 | Alder Tools | Sales | $300.00\n"
    "R-106 | Quartz Dental | Operations | $760.00\n"
    "REQUEST: Pull the Sales records and list them alphabetically by name.\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def out(self, obj):
        return json.dumps(obj)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["included_count"], 4)
        self.assertAlmostEqual(e["included_total"], 4610.0)
        self.assertEqual([r["rank"] for r in e["master_rows"]], [3, 0, 2, 4])
        self.assertEqual([r["rank"] for r in e["merge_rows"]], [0, 1, 0])
        self.assertEqual(e["merge_rows"][0]["change"], "duplicate_skipped")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.out(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, self.out(self.expected)), [])

    def test_other_sorts(self):
        for order in ("amount_high_to_low", "record_no"):
            f = copy.deepcopy(FACTS)
            f["sort_order"] = order
            e = ans.answer(f)
            self.assertEqual(check.check_grade({"input": INPUT, "expected": e}, self.out(e)), [])
        f = copy.deepcopy(FACTS)
        f["sort_order"] = "amount_high_to_low"
        e = ans.answer(f)
        self.assertEqual(e["master_rows"][3]["rank"], 1)

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.out(self.expected) + " extra"))
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.out(self.expected) + "\n```"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["included_total"]
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        del bad["master_rows"][0]["rank"]
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_wrong_values(self):
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][0]["name"] = "x"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][2]["final_amount"] = 980.0
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        bad["merge_rows"][0]["included"] = "yes"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        bad["included_total"] = 4611.0
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_swapped_ranks(self):
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][0]["rank"] = 2
        bad["master_rows"][2]["rank"] = 3
        self.assertTrue(check.check_grade(self.case, self.out(bad)))

    def test_types(self):
        bad = copy.deepcopy(self.expected)
        bad["included_count"] = "4"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][0]["rank"] = 3.5
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][0]["final_amount"] = "1200.00"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))
        ok = copy.deepcopy(self.expected)
        ok["included_count"] = 4.0
        self.assertEqual(check.check_grade(self.case, self.out(ok)), [])

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad["master_rows"][0]["record_no"] = "R-102"
        self.assertTrue(check.check_grade(self.case, self.out(bad)))


if __name__ == "__main__":
    unittest.main()
