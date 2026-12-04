import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0068" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "cash_tolerance": 5.0,
    "cash_escalation": 20.0,
    "approval_threshold": 100.0,
    "count_limits": {"void": 4, "refund": 3, "discount_override": 2, "no_sale": 5},
    "exceptions": [
        {"associate": "Dana Whitfield", "exception_type": "void", "count": 6, "total_amount": 85.0, "approved": "yes"},
        {"associate": "Omar Reyes", "exception_type": "refund", "count": 2, "total_amount": 140.0, "approved": "no"},
        {"associate": "Lena Park", "exception_type": "discount_override", "count": 3, "total_amount": 220.0, "approved": "no"},
        {"associate": "Ivan Cole", "exception_type": "no_sale", "count": 5, "total_amount": 0.0, "approved": "no"},
    ],
    "drawers": [
        {"register": "Register 1", "expected_cash": 1204.5, "counted_cash": 1204.5},
        {"register": "Register 2", "expected_cash": 980.0, "counted_cash": 972.25},
        {"register": "Register 3", "expected_cash": 1310.4, "counted_cash": 1346.15},
        {"register": "Register 4", "expected_cash": 500.0, "counted_cash": 495.0},
    ],
}

INPUT = """HARBOR STREET STORE - LOSS PREVENTION REVIEW PACKET
Guidelines: tolerance $5.00; escalate above $20.00; approval above $100.00.
Dana Whitfield | Void | 6 | $85.00 | Approved by manager
Omar Reyes | Refund | 2 | $140.00 | No manager approval
Lena Park | Discount Override | 3 | $220.00 | No manager approval
Ivan Cole | No Sale | 5 | $0.00 | No manager approval
Register 1 | $1,204.50 | $1,204.50
Register 2 | $980.00 | $972.25
Register 3 | $1,310.40 | $1,346.15
Register 4 | $500.00 | $495.00
"""


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([x["decision"] for x in e["exception_reviews"]],
                         ["over_count", "missing_approval", "both", "compliant"])
        self.assertEqual([x["status"] for x in e["drawer_reviews"]],
                         ["within_tolerance", "investigate", "escalate", "within_tolerance"])
        self.assertEqual(e["overall"], "follow_up_needed")
        self.assertEqual(e["flagged_exceptions"], 3)
        self.assertEqual(e["flagged_drawers"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["flagged_drawers"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_x_fails(self):
        bad = json.loads(self.good)
        bad["overall"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["flagged_exceptions"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["flagged_exceptions"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_variance_fails(self):
        bad = json.loads(self.good)
        bad["drawer_reviews"][1]["variance"] = 7.75
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["drawer_reviews"][2]["variance"] = 35.71
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["exception_reviews"][3]["decision"] = "over_count"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_swapped_order_fails(self):
        bad = json.loads(self.good)
        bad["exception_reviews"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_count_fix(self):
        bad = json.loads(self.good)
        bad["flagged_drawers"] = 0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(self.good)
        bad["exception_reviews"][0]["associate"] = "dana Whitfield"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
