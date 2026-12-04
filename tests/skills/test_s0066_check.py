import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0066" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "fund_name": "Harbor Growth Fund",
    "document_type": "marketing_material",
    "max_data_age_days": 90,
    "filed_expense_ratio": 0.85,
    "filed_return_1y": 6.4,
    "filed_return_5y": 7.1,
    "filed_return_10y": 8.25,
    "items": [
        {"item_id": "M-01", "metric": "expense_ratio", "stated_value": 0.85, "wording": "neutral", "legend": "attached", "data_age_days": 45},
        {"item_id": "M-02", "metric": "return_5y", "stated_value": 7.6, "wording": "neutral", "legend": "attached", "data_age_days": 30},
        {"item_id": "M-03", "metric": "return_1y", "stated_value": 6.4, "wording": "guarantee_claim", "legend": "attached", "data_age_days": 20},
        {"item_id": "M-04", "metric": "return_10y", "stated_value": 8.25, "wording": "neutral", "legend": "missing", "data_age_days": 60},
        {"item_id": "M-05", "metric": "return_1y", "stated_value": 6.4, "wording": "neutral", "legend": "attached", "data_age_days": 120},
        {"item_id": "M-06", "metric": "expense_ratio", "stated_value": 0.85, "wording": "neutral", "legend": "attached", "data_age_days": 90},
    ],
}

INPUT = (
    "COMPLIANCE REVIEW PACKET\nDocument under review: Fact Sheet, Harbor Growth Fund (Q3 draft)\n"
    "Policy: figures may be at most 90 days old.\n"
    "M-01 M-02 M-03 M-04 M-05 M-06\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        f = [i["finding"] for i in self.expected["items"]]
        self.assertEqual(f, ["ok", "figure_mismatch", "prohibited_claim", "missing_legend", "stale_data", "ok"])
        self.assertEqual(self.expected["items_flagged"], 4)
        self.assertEqual(self.expected["overall_decision"], "do_not_release")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_cleared_and_revise(self):
        facts = dict(FACTS)
        facts["items"] = [FACTS["items"][0], FACTS["items"][5]]
        self.assertEqual(ans.answer(facts)["overall_decision"], "cleared")
        facts["items"] = [FACTS["items"][3]]
        self.assertEqual(ans.answer(facts)["overall_decision"], "revise_and_resubmit")

    def test_wrong_finding_fails(self):
        bad = json.loads(self.good)
        bad["items"][1]["finding"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["items_flagged"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = json.loads(self.good)
        bad["items"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["items_flagged"] = "4"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changes_fail(self):
        bad = json.loads(self.good)
        bad["fund_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["items"][0]["item_id"] = "M-0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))

    def test_inconsistent_overall_flagged_by_runtime(self):
        bad = json.loads(self.good)
        bad["overall_decision"] = "cleared"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
