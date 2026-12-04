import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0383" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "Project: Warehouse Feeder Load Study\n"
    "Site: Harbor Supply Co Distribution Center\n"
    "Prepared by: Dana Whitlock, PE\n"
    "Study date: 2025-03-14\n"
    "Scope: existing installation, in service\n"
    "Feeder | Rated kVA | Peak demand kVA\n"
    "F-1 Dock Lighting | 150 | 96\n"
    "F-2 Cold Storage | 500 | 487\n"
    "F-3 Conveyor MCC | 400 | 428\n"
    "Corrective estimate: Replace F-3 breaker 2,450.00; Add monitoring meter 1,180.50\n"
)
FACTS = {
    "project_title": "Warehouse Feeder Load Study",
    "site": "Harbor Supply Co Distribution Center",
    "prepared_by": "Dana Whitlock, PE",
    "study_date": "2025-03-14",
    "study_type": "load_study",
    "scope": "existing_installation",
    "items": [
        {"name": "F-1 Dock Lighting", "limit": 150, "measured": 96},
        {"name": "F-2 Cold Storage", "limit": 500, "measured": 487},
        {"name": "F-3 Conveyor MCC", "limit": 400, "measured": 428},
    ],
    "cost_items": [
        {"description": "Replace F-3 breaker", "amount": 2450.0},
        {"description": "Add monitoring meter", "amount": 1180.5},
    ],
}


class S0383Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([i["rank"] for i in e["items"]], [3, 2, 1])
        self.assertEqual([i["utilization_pct"] for i in e["items"]], [64.0, 97.4, 107.0])
        self.assertEqual(e["summary"]["total_cost"], 3630.5)
        self.assertEqual(e["summary"]["recommendation"], "corrective_action_required")
        self.assertEqual(e["report_type"], "condition_report")

    def test_boundary_80_is_within(self):
        f = copy.deepcopy(FACTS)
        f["scope"] = "proposed_project"
        f["items"] = [{"name": "Recloser R7", "limit": 12, "measured": 9.6}]
        e = ans.answer(f)
        self.assertEqual(e["items"][0]["status"], "within_limit")
        self.assertEqual(e["summary"]["recommendation"], "proceed_as_designed")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected, indent=2)), [])

    def _bad(self, mutate):
        d = copy.deepcopy(self.expected)
        mutate(d)
        return json.dumps(d)

    def test_bad_outputs_fail(self):
        muts = [
            lambda d: d.pop("site"),
            lambda d: d.__setitem__("project_title", "x"),
            lambda d: d.__setitem__("study_date", "2025-03-15"),
            lambda d: d["items"][0].__setitem__("status", "near_limit"),
            lambda d: d["items"][1].__setitem__("utilization_pct", 97.5),
            lambda d: d["items"][2].__setitem__("rank", 2),
            lambda d: d["items"][0].__setitem__("name", "f-1 Dock Lighting"),
            lambda d: d["summary"].__setitem__("total_cost", 3630.51),
            lambda d: d["summary"].__setitem__("total_cost", "3630.5"),
            lambda d: d["summary"].__setitem__("item_count", "3"),
            lambda d: d["summary"].__setitem__("recommendation", "monitor_and_plan_upgrade"),
            lambda d: d.__setitem__("scope", "proposed_project"),
            lambda d: d.__setitem__("report_type", "feasibility_report"),
            lambda d: d.__setitem__("extra", 1),
            lambda d: d["items"].pop(),
            lambda d: d.__setitem__("study_type", "harmonic_study"),
        ]
        for m in muts:
            self.assertTrue(check.check_grade(self.case, self._bad(m)))

    def test_text_level_failures(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "not json"))
        self.assertTrue(check.check_grade(self.case, self.good + " junk"))
        self.assertTrue(check.check_grade(self.case, self.good[:-1] + "x"))
        self.assertTrue(check.check_grade(self.case, "[]"))

    def test_runtime_catches_inconsistency(self):
        d = copy.deepcopy(self.expected)
        d["summary"]["exceed_count"] = 0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["site"] = "Harbor Supply Company"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
