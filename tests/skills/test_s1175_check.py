import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s1175" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "service_name": "Coastal Express 214",
    "inventory": [
        {"date": "2026-05-02", "cabin": "economy", "capacity": 40, "booked": 37, "status": "open"},
        {"date": "2026-05-02", "cabin": "business", "capacity": 12, "booked": 12, "status": "open"},
        {"date": "2026-05-03", "cabin": "economy", "capacity": 40, "booked": 10, "status": "stop_sale"},
    ],
    "requests": [
        {"customer": "Harbor Supply Co", "date": "2026-05-02", "cabin": "economy", "party_size": 2},
        {"customer": "Dana Pike", "date": "2026-05-02", "cabin": "economy", "party_size": 2},
        {"customer": "Ivo Reyes", "date": "2026-05-02", "cabin": "business", "party_size": 1},
        {"customer": "Lena Ortiz", "date": "2026-05-03", "cabin": "economy", "party_size": 1},
        {"customer": "Omar Vale", "date": "2026-05-04", "cabin": "economy", "party_size": 1},
        {"customer": "Pat Lowe", "date": "2026-05-02", "cabin": "economy", "party_size": 1},
    ],
}
INPUT = "Coastal Express 214 inventory ... Harbor Supply Co, Dana Pike, Ivo Reyes, Lena Ortiz, Omar Vale, Pat Lowe"


class TestS1175(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        r = self.expected["results"]
        self.assertEqual(r[0]["decision"], "assigned")
        self.assertEqual((r[0]["first_space"], r[0]["last_space"], r[0]["open_after"]), (38, 39, 1))
        self.assertEqual(r[1]["decision"], "insufficient_space")
        self.assertEqual(r[2]["open_after"], 0)
        self.assertEqual(r[3]["decision"], "not_operating")
        self.assertEqual(r[4]["decision"], "not_operating")
        self.assertEqual((r[5]["first_space"], r[5]["last_space"]), (40, 40))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["results"][1]["decision"] = "not_operating"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = json.loads(self.good)
        bad["results"][0]["first_space"] = 37
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["results"][5]["open_after"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(self.good)
        bad["results"][0]["last_space"] = "39"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_bool_number_fails(self):
        bad = json.loads(self.good)
        bad["results"][3]["open_after"] = False
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_customer_changed_fails(self):
        bad = json.loads(self.good)
        bad["results"][0]["customer"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["results"][2]["decision"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_result_fails(self):
        bad = json.loads(self.good)
        bad["results"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_consistency(self):
        bad = json.loads(self.good)
        bad["results"][1]["first_space"] = 5
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
