import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project": "Harbor Supply Co Dock Scheduling",
    "report_date": "2025-03-14",
    "lookahead_end": "2025-03-28",
    "items": [
        {"item_id": "M1", "name": "Charter approved", "kind": "milestone", "due_date": "2025-02-10", "state": "complete", "finish_date": "2025-02-10", "percent_complete": 100},
        {"item_id": "D1", "name": "Requirements doc", "kind": "deliverable", "due_date": "2025-03-07", "state": "open", "finish_date": "2025-03-20", "percent_complete": 70},
        {"item_id": "D2", "name": "Test plan", "kind": "deliverable", "due_date": "2025-03-25", "state": "open", "finish_date": "2025-04-02", "percent_complete": 30},
        {"item_id": "M2", "name": "Pilot start", "kind": "milestone", "due_date": "2025-03-28", "state": "open", "finish_date": "2025-03-28", "percent_complete": 20},
        {"item_id": "M3", "name": "Rollout", "kind": "milestone", "due_date": "2025-06-01", "state": "open", "finish_date": "2025-06-01", "percent_complete": 0},
        {"item_id": "M4", "name": "Vendor selected", "kind": "milestone", "due_date": "2025-02-28", "state": "complete", "finish_date": "2025-03-03", "percent_complete": 100},
    ],
}

INPUT = (
    "PROJECT STATUS TRACKER - Harbor Supply Co Dock Scheduling\n"
    "Report date: 2025-03-14 | Look-ahead through: 2025-03-28\n"
    "M1 | Charter approved | Milestone | 2025-02-10 | Complete | 2025-02-10 | 100%\n"
    "D1 | Requirements doc | Deliverable | 2025-03-07 | In progress | 2025-03-20 | 70%\n"
    "D2 | Test plan | Deliverable | 2025-03-25 | In progress | 2025-04-02 | 30%\n"
    "M2 | Pilot start | Milestone | 2025-03-28 | In progress | 2025-03-28 | 20%\n"
    "M3 | Rollout | Milestone | 2025-06-01 | Not started | 2025-06-01 | 0%\n"
    "M4 | Vendor selected | Milestone | 2025-02-28 | Complete | 2025-03-03 | 100%\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        statuses = [r["status"] for r in self.expected["items"]]
        self.assertEqual(statuses, ["done_on_time", "overdue", "slipping", "at_risk", "on_track", "done_late"])
        self.assertEqual(self.expected["overall"], "red")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, "not json"))

    def test_wrong_status(self):
        bad = copy.deepcopy(self.expected)
        bad["items"][1]["status"] = "slipping"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_consistent_but_wrong(self):
        bad = copy.deepcopy(self.expected)
        bad["items"][4]["status"] = "at_risk"
        bad["at_risk_count"] = 2
        self.assertEqual(check.check_runtime(INPUT, json.dumps(bad)), [])
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_inconsistent_counts(self):
        bad = copy.deepcopy(self.expected)
        bad["overdue_count"] = 3
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_runtime_does_not_leak(self):
        bad = copy.deepcopy(self.expected)
        bad["overall"] = "green"
        lines = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(lines)
        self.assertFalse(any("red" == l.split()[-1] for l in lines))

    def test_type_changes(self):
        bad = copy.deepcopy(self.expected)
        bad["overdue_count"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["overdue_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["project"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_field_and_dropped_item(self):
        bad = copy.deepcopy(self.expected)
        del bad["overall"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["items"] = bad["items"][:-1]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_project_case_change(self):
        bad = copy.deepcopy(self.expected)
        bad["project"] = bad["project"].lower()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_green_example(self):
        facts = {
            "project": "Quillon Depot Fit-Out",
            "report_date": "2025-09-02",
            "lookahead_end": "2025-09-16",
            "items": [
                {"item_id": "D-01", "name": "Floor plan drawings", "kind": "deliverable", "due_date": "2025-08-20", "state": "complete", "finish_date": "2025-08-19", "percent_complete": 100},
                {"item_id": "M-01", "name": "Permit issued", "kind": "milestone", "due_date": "2025-09-02", "state": "open", "finish_date": "2025-09-02", "percent_complete": 90},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["overall"], "green")
        self.assertEqual(out["items"][1]["status"], "on_track")


if __name__ == "__main__":
    unittest.main()
