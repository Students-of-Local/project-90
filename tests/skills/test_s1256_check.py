import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1256" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1256_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "log",
    "expected": {
        "office": "Riverside Municipal Clerk",
        "as_of_date": "2026-03-20",
        "overdue_count": 1,
        "items": [
            {"ref": "CR-0412", "owner": "Ortega Records Unit", "follow_up_due": "2026-03-15",
             "days_outstanding": 19, "status": "awaiting_reply", "overdue": "yes"},
            {"ref": "CR-0415", "owner": "Halvorsen Licensing", "follow_up_due": "2026-03-24",
             "days_outstanding": 10, "status": "reply_sent", "overdue": "no"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1256Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_overdue_flag_fails(self):
        bad = json.loads(GOOD)
        bad["items"][1]["overdue"] = "yes"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_days_type_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["days_outstanding"] = "19"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = json.loads(GOOD)
        bad["items"] = bad["items"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_due_date_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["follow_up_due"] = "2026-03-16"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
