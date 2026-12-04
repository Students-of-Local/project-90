import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0276" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

REPORT = (
    "Change request CHG-4471 - Payroll tax table update\n"
    "Pass tolerance: +/- 0.50\n"
    "TC-01 | Critical | in scope | expected 1,250.00 | actual 1,250.40\n"
    "TC-02 | Major | in scope | expected 88 | actual 91 | defect DEF-221 logged\n"
    "TC-03 | Minor | deferred to next release | expected 10 | actual 25\n"
    "TC-04 | Critical | in scope | expected 300 | actual 300\n"
)

FACTS = {
    "change_id": "CHG-4471",
    "tolerance": 0.5,
    "test_cases": [
        {"case_id": "TC-01", "priority": "critical", "scope": "in_scope", "expected_value": 1250.0, "actual_value": 1250.4},
        {"case_id": "TC-02", "priority": "major", "scope": "in_scope", "expected_value": 88, "actual_value": 91},
        {"case_id": "TC-03", "priority": "minor", "scope": "deferred", "expected_value": 10, "actual_value": 25},
        {"case_id": "TC-04", "priority": "critical", "scope": "in_scope", "expected_value": 300, "actual_value": 300},
    ],
}


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": REPORT, "expected": self.expected}

    def test_expected_values(self):
        self.assertEqual(self.expected["decision"], "conditional_go")
        self.assertEqual(
            [r["outcome"] for r in self.expected["results"]], ["pass", "fail", "deferred", "pass"]
        )
        self.assertEqual((self.expected["passed"], self.expected["failed"], self.expected["deferred"]), (2, 1, 1))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(REPORT, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(self.expected) + "\n```"
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_bad_outputs_fail(self):
        bad = []
        e = json.loads(json.dumps(self.expected))
        e["decision"] = "go"
        bad.append(json.dumps(e))
        e = json.loads(json.dumps(self.expected))
        e["results"][1]["outcome"] = "pass"
        bad.append(json.dumps(e))
        e = json.loads(json.dumps(self.expected))
        e["change_id"] = "x"
        bad.append(json.dumps(e))
        e = json.loads(json.dumps(self.expected))
        e["passed"] = "2"
        bad.append(json.dumps(e))
        e = json.loads(json.dumps(self.expected))
        del e["deferred"]
        bad.append(json.dumps(e))
        e = json.loads(json.dumps(self.expected))
        e["results"][0]["case_id"] = "TC-02"
        bad.append(json.dumps(e))
        bad.append(json.dumps(self.expected) + " extra")
        bad.append("")
        bad.append("[]")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b)

    def test_inconsistent_counts_flagged(self):
        e = json.loads(json.dumps(self.expected))
        e["failed"] = 2
        self.assertTrue(check.check_runtime(REPORT, json.dumps(e)))

    def test_critical_fail_is_no_go(self):
        facts = json.loads(json.dumps(FACTS))
        facts["test_cases"][3]["actual_value"] = 290
        self.assertEqual(answer_mod.answer(facts)["decision"], "no_go")

    def test_three_minor_fails_conditional(self):
        facts = {
            "change_id": "CHG-7788",
            "tolerance": 1,
            "test_cases": [
                {"case_id": "TC-%d" % i, "priority": "minor", "scope": "in_scope", "expected_value": 5, "actual_value": 9}
                for i in range(3)
            ],
        }
        self.assertEqual(answer_mod.answer(facts)["decision"], "conditional_go")
        facts["test_cases"] = facts["test_cases"][:2]
        self.assertEqual(answer_mod.answer(facts)["decision"], "go")


if __name__ == "__main__":
    unittest.main()
