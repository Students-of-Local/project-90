import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")

FACTS = {
    "company": "Harbor Supply Co",
    "metric": "on_time_rate",
    "deliveries": [
        {"ref": "PO-1001", "promised": "2026-03-02", "delivered": "2026-03-02"},
        {"ref": "PO-1002", "promised": "2026-03-04", "delivered": "2026-03-06"},
        {"ref": "PO-1003", "promised": "2026-03-09", "delivered": "2026-03-08"},
        {"ref": "PO-1004", "promised": "2026-03-12", "delivered": "2026-03-12"},
    ],
    "order_lines": [],
    "cogs_entries": [],
    "inventory_counts": [],
    "inspections": [],
}
INPUT = "Harbor Supply Co - Delivery log, March. Report the on-time delivery rate.\nPO-1001 promised 2026-03-02 delivered 2026-03-02"


class RateMetricsCheck(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertEqual(self.expected["result"], 75.0)
        self.assertEqual(self.expected["numerator"], 3.0)

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])

    def test_other_metrics(self):
        f = dict(FACTS, metric="defect_percent", deliveries=[], inspections=[
            {"ref": "L-17", "inspected": 480, "defective": 12},
            {"ref": "L-18", "inspected": 520, "defective": 9},
            {"ref": "L-19", "inspected": 500, "defective": 14}])
        exp = ANS.answer(f)
        self.assertEqual(exp["result"], 2.33)
        self.assertEqual(CHECK.check_grade({"input": INPUT, "expected": exp}, json.dumps(exp)), [])
        f2 = dict(f, metric="average_defects_per_lot")
        self.assertEqual(ANS.answer(f2)["result"], 11.67)

    def test_wrong_result_fails(self):
        bad = dict(self.expected, result=66.67)
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["unit"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.expected, numerator="3")
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_company_changed_fails(self):
        bad = dict(self.expected, company="x")
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " ok"))
        self.assertTrue(CHECK.check_grade(self.case, ""))
        self.assertTrue(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"))


if __name__ == "__main__":
    unittest.main()
