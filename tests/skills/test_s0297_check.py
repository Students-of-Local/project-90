import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0297" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site_name": "Harbor Supply Co",
    "entries": [
        {"ticket_id": "WEB-310", "system": "Order Tracker", "event_kind": "outage", "audience": "all_visitors", "impact_minutes": 95},
        {"ticket_id": "WEB-311", "system": "Gift Card Lookup", "event_kind": "slowdown", "audience": "account_holders", "impact_minutes": 40},
        {"ticket_id": "WEB-298", "system": "Checkout", "event_kind": "fixed", "audience": "all_visitors", "impact_minutes": 130},
        {"ticket_id": "WEB-297", "system": "Search", "event_kind": "fixed", "audience": "account_holders", "impact_minutes": 59},
        {"ticket_id": "WEB-315", "system": "Admin Console", "event_kind": "maintenance", "audience": "staff", "impact_minutes": 45},
        {"ticket_id": "WEB-316", "system": "Wishlist", "event_kind": "release", "audience": "account_holders", "impact_minutes": 10},
        {"ticket_id": "WEB-320", "system": "Help Center", "event_kind": "fixed", "audience": "staff", "impact_minutes": 200},
    ],
}

INPUT = (
    "Harbor Supply Co - Web Operations Log\n"
    "WEB-310 | Order Tracker | outage | public site | 95\n"
    "WEB-311 | Gift Card Lookup | slow | account holders | 40\n"
    "WEB-298 | Checkout | resolved | all visitors | 130\n"
    "WEB-297 | Search | fixed | logged-in users | 59\n"
    "WEB-315 | Admin Console | maintenance window | staff only | 45\n"
    "WEB-316 | Wishlist | release 4.2 | account holders | 10\n"
    "WEB-320 | Help Center | fixed | internal users | 200\n"
)


class TestS0297(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_rules(self):
        n = self.expected["notices"]
        self.assertEqual(n[0]["channel"], "banner_and_email")
        self.assertEqual(n[1]["channel"], "banner")
        self.assertEqual(n[2]["channel"], "banner_and_email")
        self.assertEqual(n[3]["channel"], "banner")
        self.assertEqual((n[4]["channel"], n[4]["lead_days"]), ("email", 7))
        self.assertEqual((n[5]["channel"], n[5]["lead_days"]), ("banner", 3))
        self.assertEqual(n[6]["channel"], "email")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_float_whole_lead_passes(self):
        d = copy.deepcopy(self.expected)
        d["notices"][4]["lead_days"] = 7.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_drop_field(self):
        d = copy.deepcopy(self.expected)
        del d["notices"][0]["channel"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        del d["site"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x(self):
        d = copy.deepcopy(self.expected)
        d["site"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_type_change(self):
        d = copy.deepcopy(self.expected)
        d["notices"][0]["lead_days"] = "0"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["notices"][0]["lead_days"] = False
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["notices"][0]["lead_days"] = 0.5
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change(self):
        d = copy.deepcopy(self.expected)
        d["notices"][1]["system"] = "Gift Card Lookup2"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["notices"][0]["ticket_id"] = "WEB-311"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_channel_and_type(self):
        d = copy.deepcopy(self.expected)
        d["notices"][2]["channel"] = "banner"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["notices"][0]["notice_type"] = "outage"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered_or_dropped(self):
        d = copy.deepcopy(self.expected)
        d["notices"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["notices"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_runtime_fix_lines(self):
        d = copy.deepcopy(self.expected)
        d["notices"][4]["channel"] = "banner"
        fixes = check.check_runtime(INPUT, json.dumps(d))
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))

    def test_extra_key(self):
        d = copy.deepcopy(self.expected)
        d["extra"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
