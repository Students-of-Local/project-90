import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0881" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site": "Harbor Supply Co",
    "officer": "Dana Whitfield",
    "shift_date": "2026-03-14",
    "entries": [
        {"time": "06:05", "location": "Main Gate", "event": "gate_check", "police_notified": "no"},
        {"time": "09:15", "location": "Warehouse 2", "event": "equipment_damage", "police_notified": "no"},
        {"time": "11:30", "location": "Parking Lot C", "event": "unauthorized_person", "police_notified": "no"},
        {"time": "13:50", "location": "Office Annex", "event": "property_damage", "police_notified": "yes"},
    ],
}
INPUT = (
    "SHIFT LOG - Harbor Supply Co\nDate: 2026-03-14 Officer: Dana Whitfield\n"
    "06:05 Main Gate - gate locked.\n09:15 Warehouse 2 - forklift damaged. Police not called.\n"
    "11:30 Parking Lot C - trespasser.\n13:50 Office Annex - window broken. Police called.\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["irregularity_count"], 3)
        self.assertEqual(EXPECTED["report_type"], "incident_report")
        self.assertEqual(EXPECTED["entries"][1]["follow_up"], "supervisor_report")
        self.assertEqual(EXPECTED["entries"][2]["follow_up"], "supervisor_and_police_report")

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check.check_grade(CASE, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_fenced_valid_passes(self):
        out = "```json\n" + json.dumps(EXPECTED, indent=1) + "\n```"
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_quiet_shift(self):
        facts = {"site": "Quillon Depot", "officer": "Marcus Ode", "shift_date": "2026-07-02",
                 "entries": [{"time": "22:00", "location": "Perimeter Fence", "event": "patrol_completed", "police_notified": "yes"}]}
        exp = ans.answer(facts)
        self.assertEqual(exp["report_type"], "daily_log_only")
        self.assertEqual(exp["entries"][0]["follow_up"], "none")
        case = {"input": "Quillon Depot 2026-07-02 Marcus Ode\n22:00 Perimeter Fence rounds done", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])

    def _bad(self, mutate):
        d = copy.deepcopy(EXPECTED)
        mutate(d)
        self.assertTrue(check.check_grade(CASE, json.dumps(d)))

    def test_wrong_follow_up(self):
        self._bad(lambda d: d["entries"][1].update(follow_up="supervisor_and_police_report"))

    def test_wrong_location_case(self):
        self._bad(lambda d: d["entries"][2].update(location="parking Lot C"))

    def test_wrong_count(self):
        self._bad(lambda d: d.update(irregularity_count=2))

    def test_count_as_string(self):
        self._bad(lambda d: d.update(irregularity_count="3"))

    def test_dropped_field(self):
        self._bad(lambda d: d.pop("officer"))

    def test_first_text_x(self):
        self._bad(lambda d: d.update(site="x"))

    def test_wrong_date(self):
        self._bad(lambda d: d.update(shift_date="2026-03-15"))

    def test_dropped_entry(self):
        self._bad(lambda d: d["entries"].pop(0))

    def test_wrong_type_field(self):
        self._bad(lambda d: d.update(entries="none"))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))

    def test_empty(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_one_char_change(self):
        out = json.dumps(EXPECTED).replace("Warehouse 2", "Warehouse 3")
        self.assertTrue(check.check_grade(CASE, out))


if __name__ == "__main__":
    unittest.main()
