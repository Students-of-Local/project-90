import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s1037" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s1037_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")


def R(src, rid, name, dept, amt):
    return {"source": src, "record_id": rid, "name": name, "department": dept, "amount": amt}


FACTS = {
    "request_department": "Billing",
    "request_min_amount": 3000,
    "records": [
        R("master", "V-101", "Harbor Supply Co", "Billing", 4200),
        R("master", "V-102", "Birch & Lane", "Records", 900),
        R("master", "V-103", "Kestrel Print", "Accounts", 1500),
        R("master", "V-104", "Delta Freight", "Billing", 2750),
        R("incoming", "V-104", "Delta Freight", "Billing", 3300),
        R("incoming", "V-105", "Cobalt Office Supply", "Accounts", 800),
        R("incoming", "V-102", "Birch & Lane", "Billing", 5100),
    ],
}


def make_input(facts):
    lines = ["REQUEST: pull %s accounts of %s or more." % (facts["request_department"], format(facts["request_min_amount"], ","))]
    for sec, label in (("master", "MASTER LIST"), ("incoming", "INCOMING BATCH")):
        lines.append(label)
        for r in facts["records"]:
            if r["source"] == sec:
                lines.append("%s | %s | %s | %s" % (r["record_id"], r["name"], r["department"], format(r["amount"], ",")))
    return "\n".join(lines)


class TestS1037(unittest.TestCase):
    def setUp(self):
        self.exp = ANS.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.exp}
        self.good = json.dumps(self.exp)

    def bad(self, mutate):
        o = copy.deepcopy(self.exp)
        mutate(o)
        return json.dumps(o)

    def test_answer_values(self):
        self.assertEqual(self.exp["grand_total"], 14900)
        self.assertEqual(self.exp["retrieved_count"], 3)
        self.assertEqual(self.exp["retrieved_total"], 12600)
        self.assertEqual([r["sort_rank"] for r in self.exp["records"]], [5, 0, 2, 0, 4, 1, 3])

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(self.case["input"], self.good), [])
        self.assertEqual(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_and_junk(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))
        self.assertTrue(CHECK.check_grade(self.case, self.good + " done"))
        self.assertTrue(CHECK.check_grade(self.case, "{}"))

    def test_dropped_field(self):
        self.assertTrue(CHECK.check_grade(self.case, self.bad(lambda o: o.pop("grand_total"))))
        self.assertTrue(CHECK.check_grade(self.case, self.bad(lambda o: o["records"][0].pop("name"))))

    def test_text_changes(self):
        def m(o):
            o["records"][0]["name"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

        def m2(o):
            o["records"][0]["record_id"] = "V-102"
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m2)))

    def test_wrong_types(self):
        def m(o):
            o["merged_count"] = "5"
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

        def m2(o):
            o["records"][0]["current_amount"] = 4200.0
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m2)))

        def m3(o):
            o["grand_total"] = True
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m3)))

    def test_wrong_rank(self):
        def m(o):
            o["records"][0]["sort_rank"], o["records"][2]["sort_rank"] = 2, 5
        self.assertTrue(CHECK.check_runtime(self.case["input"], self.bad(m)))
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

    def test_wrong_disposition(self):
        def m(o):
            o["records"][1]["disposition"] = "kept"
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

    def test_wrong_totals(self):
        def m(o):
            o["department_totals"][1]["total"] += 1
        self.assertTrue(CHECK.check_runtime(self.case["input"], self.bad(m)))
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

    def test_consistent_but_wrong_retrieval(self):
        def m(o):
            for r in o["records"]:
                r["retrieved"] = "no"
            o["retrieved_count"] = 0
            o["retrieved_total"] = 0
        self.assertTrue(CHECK.check_grade(self.case, self.bad(m)))

    def test_second_example_boundary(self):
        facts = {
            "request_department": "Records",
            "request_min_amount": 1200,
            "records": [
                R("master", "K-20", "Lantern Press", "Records", 1200),
                R("master", "K-21", "Oak Hill Storage", "Records", 800),
                R("incoming", "K-21", "Oak Hill Storage", "Records", 1850),
                R("incoming", "K-23", "Zenith Courier", "Billing", 640),
            ],
        }
        exp = ANS.answer(facts)
        case = {"input": make_input(facts), "expected": exp}
        self.assertEqual(exp["retrieved_count"], 2)
        self.assertEqual(CHECK.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
