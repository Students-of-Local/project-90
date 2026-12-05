import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0900" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "property_name": "Harbor Lights Casino",
    "shift_date": "2026-03-14",
    "shift_start": "22:00",
    "existing_log": [
        {"entry_no": 12, "time": "22:40", "location": "Table BJ-04", "category": "routine_activity"},
        {"entry_no": 13, "time": "23:15", "location": "Cage window 2", "category": "procedure_violation"},
    ],
    "observations": [
        {"time": "00:20", "location": "Table BJ-04", "category": "cheating_suspected", "amount_at_risk": 1200},
        {"time": "23:15", "location": "Cage window 2", "category": "procedure_violation", "amount_at_risk": 0},
        {"time": "23:50", "location": "Slot bank C", "category": "medical_safety", "amount_at_risk": 0},
    ],
}
INPUT = (
    "Harbor Lights Casino - Surveillance Shift Notebook\nShift date 2026-03-14, shift start 22:00\n"
    "#12 | 22:40 | Table BJ-04 | routine\n#13 | 23:15 | Cage window 2 | fill slip not signed\n"
    "- 00:20 Table BJ-04: chip palming $1,200\n- 23:15 Cage window 2: fill slip not signed $0\n"
    "- 23:50 Slot bank C: patron fell $0\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        e = self.exp
        self.assertEqual(e["entries"][0]["logged_at"], "2026-03-15T00:20:00Z")
        self.assertEqual([x["entry_no"] for x in e["entries"]], [15, 0, 14])
        self.assertEqual(e["next_entry_no"], 16)
        self.assertEqual(e["shift_close"], "notify_supervisor")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_bad_outputs_fail(self):
        bad = []
        o = json.loads(self.good)
        del o["shift_close"]
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["property"] = "x"
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["added_count"] = "2"
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["entries"][0]["logged_at"] = "2026-03-14T00:20:00Z"
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["entries"][1]["action"] = "add_to_log"
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["entries"][0]["entry_no"] = 14
        o["entries"][2]["entry_no"] = 15
        bad.append(json.dumps(o))
        o = json.loads(self.good)
        o["entries"][2]["priority"] = "low"
        bad.append(json.dumps(o))
        bad.append(self.good + " extra")
        bad.append("")
        bad.append("{}")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b)

    def test_midnight_rollover_and_month_end(self):
        f = json.loads(json.dumps(FACTS))
        f["shift_date"] = "2026-03-31"
        r = ans.answer(f)
        self.assertEqual(r["entries"][0]["logged_at"], "2026-04-01T00:20:00Z")

    def test_priority_by_amount(self):
        f = json.loads(json.dumps(FACTS))
        f["observations"] = [
            {"time": "23:00", "location": "Cage window 1", "category": "routine_activity", "amount_at_risk": 5000},
            {"time": "23:10", "location": "Cage window 1", "category": "routine_activity", "amount_at_risk": 1000},
            {"time": "23:20", "location": "Cage window 1", "category": "routine_activity", "amount_at_risk": 999},
        ]
        r = ans.answer(f)
        self.assertEqual([x["priority"] for x in r["entries"]], ["high", "medium", "low"])


if __name__ == "__main__":
    unittest.main()
