import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1170" / "scripts"


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, ROOT / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s1170_check", "check.py")
ans = _load("s1170_answer", "answer.py")

FACTS = {
    "team_name": "Claims Intake Desk",
    "week_start": "2026-03-02",
    "closed_date": "2026-03-04",
    "staff": [
        {"name": "Marisol Vega", "skill": "data_entry", "hours_per_day": 6, "day_off": "none"},
        {"name": "Dev Okafor", "skill": "data_entry", "hours_per_day": 4, "day_off": "fri"},
        {"name": "Lina Brandt", "skill": "records", "hours_per_day": 8, "day_off": "mon"},
    ],
    "tasks": [
        {"task_name": "Month-end invoice batch", "skill": "data_entry", "hours": 12, "due_date": "2026-03-06"},
        {"task_name": "Archive box 14 re-file", "skill": "records", "hours": 12, "due_date": "2026-03-05"},
        {"task_name": "Vendor form keying", "skill": "data_entry", "hours": 8, "due_date": "2026-03-05"},
        {"task_name": "Audit folder labels", "skill": "records", "hours": 14, "due_date": "2026-03-06"},
    ],
}

INPUT = (
    "Claims Intake Desk - week of 2026-03-02. Office closed Wed 2026-03-04 (staff training).\n"
    "Roster: 1 Marisol Vega, data entry, 6 h/day, no day off | 2 Dev Okafor, keying, 4 h/day, off Fri | "
    "3 Lina Brandt, records, 8 h/day, off Mon\n"
    "Queue:\n1 Month-end invoice batch - keying - 12 h - due 2026-03-06\n"
    "2 Archive box 14 re-file - filing - 12 h - due 2026-03-05\n"
    "3 Vendor form keying - data entry - 8 h - due 2026-03-05\n"
    "4 Audit folder labels - records - 14 h - due 2026-03-06\n"
)

EXPECTED = {
    "issue_date": "2026-02-27",
    "assignments": [
        {"task_name": "Month-end invoice batch", "staff_no": 2, "start_date": "2026-03-02", "finish_date": "2026-03-05", "internal_deadline": "2026-03-05", "status": "on_track"},
        {"task_name": "Archive box 14 re-file", "staff_no": 3, "start_date": "2026-03-03", "finish_date": "2026-03-05", "internal_deadline": "2026-03-03", "status": "at_risk"},
        {"task_name": "Vendor form keying", "staff_no": 1, "start_date": "2026-03-02", "finish_date": "2026-03-03", "internal_deadline": "2026-03-03", "status": "on_track"},
        {"task_name": "Audit folder labels", "staff_no": 3, "start_date": "2026-03-05", "finish_date": "2026-03-10", "internal_deadline": "2026-03-05", "status": "late"},
    ],
    "staff_load": [
        {"name": "Marisol Vega", "work_days": 4, "week_hours": 24, "assigned_hours": 8, "status": "fits_week"},
        {"name": "Dev Okafor", "work_days": 3, "week_hours": 12, "assigned_hours": 12, "status": "fits_week"},
        {"name": "Lina Brandt", "work_days": 3, "week_hours": 24, "assigned_hours": 26, "status": "spills_over"},
    ],
}

CASE = {"input": INPUT, "expected": EXPECTED}


class S1170Test(unittest.TestCase):
    def test_answer_matches_hand_work(self):
        self.assertEqual(ans.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_second_example_runs(self):
        facts = {
            "team_name": "Harbor Supply Co Back Office",
            "week_start": "2026-04-06",
            "closed_date": "2026-04-06",
            "staff": [
                {"name": "Tomas Reyes", "skill": "customer_desk", "hours_per_day": 7, "day_off": "none"},
                {"name": "Priya Nair", "skill": "billing", "hours_per_day": 6, "day_off": "wed"},
                {"name": "Greta Lindqvist", "skill": "billing", "hours_per_day": 8, "day_off": "none"},
                {"name": "Omar Haddad", "skill": "records", "hours_per_day": 5, "day_off": "fri"},
            ],
            "tasks": [
                {"task_name": "Overdue account letters", "skill": "billing", "hours": 18, "due_date": "2026-04-10"},
                {"task_name": "Walk-in queue coverage", "skill": "customer_desk", "hours": 20, "due_date": "2026-04-09"},
                {"task_name": "Case file purge list", "skill": "records", "hours": 9, "due_date": "2026-04-08"},
                {"task_name": "Refund batch reconciliation", "skill": "billing", "hours": 11, "due_date": "2026-04-07"},
                {"task_name": "Intake log cleanup", "skill": "records", "hours": 6, "due_date": "2026-04-13"},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["issue_date"], "2026-04-03")
        self.assertEqual(len(out["assignments"]), 5)
        text = " ".join([s["name"] for s in facts["staff"]] + [t["task_name"] for t in facts["tasks"]])
        case = {"input": text, "expected": out}
        self.assertEqual(check.check_grade(case, json.dumps(out)), [])

    def _bad(self, mutate):
        out = copy.deepcopy(EXPECTED)
        mutate(out)
        return json.dumps(out)

    def test_bad_outputs_fail(self):
        def drop(o):
            del o["issue_date"]

        def first_text(o):
            o["assignments"][0]["task_name"] = "x"

        def staff_no(o):
            o["assignments"][0]["staff_no"] = 1

        def staff_no_str(o):
            o["assignments"][0]["staff_no"] = "2"

        def date_off(o):
            o["assignments"][3]["finish_date"] = "2026-03-09"

        def status(o):
            o["assignments"][1]["status"] = "late"

        def load_status(o):
            o["staff_load"][1]["status"] = "spills_over"

        def hours(o):
            o["staff_load"][2]["assigned_hours"] = 25

        def swap(o):
            o["assignments"].reverse()

        def char(o):
            o["staff_load"][0]["name"] = "Marisol Vegb"

        for m in (drop, first_text, staff_no, staff_no_str, date_off, status, load_status, hours, swap, char):
            self.assertTrue(check.check_grade(CASE, self._bad(m)), m.__name__)
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " extra"))
        self.assertTrue(check.check_grade(CASE, ""))
        self.assertTrue(check.check_grade(CASE, "{}"))
        self.assertTrue(check.check_runtime(INPUT, "not json"))


if __name__ == "__main__":
    unittest.main()
