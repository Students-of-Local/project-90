import copy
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
    "spaces": [
        {"space_id": "C1-1A", "travel_date": "2026-06-02", "space_class": "standard", "status": "open"},
        {"space_id": "C1-1B", "travel_date": "2026-06-02", "space_class": "standard", "status": "open"},
        {"space_id": "C1-2A", "travel_date": "2026-06-02", "space_class": "standard", "status": "booked"},
        {"space_id": "C1-3A", "travel_date": "2026-06-02", "space_class": "premium", "status": "open"},
        {"space_id": "C1-1A", "travel_date": "2026-06-03", "space_class": "standard", "status": "open"},
    ],
    "requests": [
        {"customer": "Harbor Supply Co", "travel_date": "2026-06-02", "space_class": "standard", "party_size": 2},
        {"customer": "Dana Okoye", "travel_date": "2026-06-02", "space_class": "standard", "party_size": 1},
        {"customer": "Lee Park", "travel_date": "2026-06-02", "space_class": "premium", "party_size": 1},
    ],
}
INPUT = (
    "Seat | Date | Class | Status\n"
    "C1-1A | 2026-06-02 | standard | open\nC1-1B | 2026-06-02 | standard | open\n"
    "C1-2A | 2026-06-02 | standard | booked\nC1-3A | 2026-06-02 | premium | open\n"
    "C1-1A | 2026-06-03 | standard | open\nRequests:\n"
    "1. Harbor Supply Co - 2026-06-02 - standard - 2\n2. Dana Okoye - 2026-06-02 - standard - 1\n"
    "3. Lee Park - 2026-06-02 - premium - 1\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual([r["decision"] for r in EXPECTED["requests"]], ["assigned", "not_available", "assigned"])
        self.assertEqual([s["assigned_request"] for s in EXPECTED["spaces"]], [1, 1, 0, 3, 0])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_whole_float_ok(self):
        out = json.dumps(EXPECTED).replace('"open_matching": 2', '"open_matching": 2.0')
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_bad_outputs_fail(self):
        good = json.dumps(EXPECTED)
        self.assertTrue(check_bad(""))
        self.assertTrue(check.check_grade(CASE, good + " extra"))
        self.assertTrue(check.check_grade(CASE, "```json\n" + good + "\n```"))
        b = copy.deepcopy(EXPECTED)
        b["requests"][1]["decision"] = "assigned"
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        b = copy.deepcopy(EXPECTED)
        b["requests"][0]["customer"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        b = copy.deepcopy(EXPECTED)
        del b["spaces"]
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        b = copy.deepcopy(EXPECTED)
        b["spaces"][3]["assigned_request"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        b = copy.deepcopy(EXPECTED)
        b["spaces"][4]["assigned_request"] = 2
        b["requests"][1].update(decision="assigned", spaces_assigned=1, open_matching=1)
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        b = copy.deepcopy(EXPECTED)
        b["requests"][2]["open_matching"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(b)))


def check_bad(out):
    return check.check_grade(CASE, out)


if __name__ == "__main__":
    unittest.main()
