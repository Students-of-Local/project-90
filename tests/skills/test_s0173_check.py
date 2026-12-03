import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0173" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "subject_name": "Harbor Supply Co",
    "related_parties": ["Dale Quist", "Quist Holdings LLC"],
    "scope_start": "2023-01-01",
    "scope_end": "2023-12-31",
    "documents": [
        {"doc_id": "D-01", "doc_type": "bank_statement", "holder": "Harbor Supply Co", "doc_date": "2023-03-31", "status": "in_file"},
        {"doc_id": "D-02", "doc_type": "invoice", "holder": "Quist Holdings LLC", "doc_date": "2023-06-15", "status": "not_in_file"},
        {"doc_id": "D-03", "doc_type": "wire_record", "holder": "Harbor Supply Co", "doc_date": "2024-02-10", "status": "not_in_file"},
        {"doc_id": "D-04", "doc_type": "email", "holder": "Harbor Supply Co", "doc_date": "2023-05-02", "status": "in_file"},
        {"doc_id": "D-05", "doc_type": "tax_return", "holder": "Northgate Foods", "doc_date": "2023-04-15", "status": "not_in_file"},
        {"doc_id": "D-06", "doc_type": "payroll_register", "holder": "Dale Quist", "doc_date": "2023-12-31", "status": "not_in_file"},
    ],
}
INPUT = (
    "Case 24-117. Subject: Harbor Supply Co. Related parties: Dale Quist; Quist Holdings LLC.\n"
    "Review period 2023-01-01 through 2023-12-31.\n"
    "D-01 | Bank statement | Harbor Supply Co | 2023-03-31 | RECEIVED\n"
    "D-02 | Invoice | Quist Holdings LLC | 2023-06-15 | OUTSTANDING\n"
    "D-03 | Wire transfer record | Harbor Supply Co | 2024-02-10 | OUTSTANDING\n"
    "D-04 | Email correspondence | Harbor Supply Co | 2023-05-02 | RECEIVED\n"
    "D-05 | Tax return | Northgate Foods | 2023-04-15 | OUTSTANDING\n"
    "D-06 | Payroll register | Dale Quist | 2023-12-31 | OUTSTANDING\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_expected_values(self):
        acts = [d["action"] for d in self.exp["documents"]]
        self.assertEqual(acts, ["already_held", "gather", "exclude", "exclude", "exclude", "gather"])
        self.assertEqual(self.exp["gather_count"], 2)
        self.assertEqual(self.exp["documents"][5]["source"], "client_accounting")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.exp)), [])

    def test_float_whole_count_passes(self):
        o = json.loads(json.dumps(self.exp))
        o["gather_count"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_bad_outputs_fail(self):
        good = json.loads(json.dumps(self.exp))
        bads = []
        b = json.loads(json.dumps(good)); b["documents"][0]["action"] = "gather"; bads.append(b)
        b = json.loads(json.dumps(good)); b["documents"][1]["source"] = "bank"; bads.append(b)
        b = json.loads(json.dumps(good)); b["gather_count"] = 3; bads.append(b)
        b = json.loads(json.dumps(good)); b["gather_count"] = "2"; bads.append(b)
        b = json.loads(json.dumps(good)); b["documents"][0]["doc_id"] = "x"; bads.append(b)
        b = json.loads(json.dumps(good)); del b["documents"]; bads.append(b)
        b = json.loads(json.dumps(good)); b["documents"].pop(); bads.append(b)
        b = json.loads(json.dumps(good)); b["documents"][5]["doc_id"] = "D-0"; bads.append(b)
        b = json.loads(json.dumps(good)); b["documents"][2]["action"] = "already_held"; bads.append(b)
        for b in bads:
            self.assertTrue(check.check_grade(self.case, json.dumps(b)))

    def test_text_problems_fail(self):
        good = json.dumps(self.exp)
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, good + " extra"))
        self.assertTrue(check.check_grade(self.case, "```json\n" + good + "\n```"))
        self.assertTrue(check.check_grade(self.case, good.replace("gather", "gathe", 1)))


if __name__ == "__main__":
    unittest.main()
