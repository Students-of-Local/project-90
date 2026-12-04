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
ans = _load("answer")

INPUT = (
    "CHANGE REQUEST CR-4821 - Harbor Supply Co Order Portal, tax-rule update\n"
    "ID     | Test                    | Result  | Defect severity\n"
    "TC-101 | Tax on domestic order   | PASS    | -\n"
    "TC-102 | Tax on export order     | FAIL    | Major\n"
    "TC-103 | Invoice PDF layout      | FAIL    | Minor\n"
    "TC-104 | Refund after tax change | BLOCKED | -\n"
    "TC-105 | Rounding of line tax    | PASS    | -\n"
    "TC-106 | Audit log entry         | NOT RUN | -\n"
    "Exit criteria: pass rate at least 60%; open major defects allowed: 1.\n"
)
FACTS = {
    "change_id": "CR-4821",
    "system_name": "Harbor Supply Co Order Portal",
    "min_pass_percent": 60,
    "max_major_allowed": 1,
    "tests": [
        {"test_id": "TC-101", "result": "passed", "severity": "none"},
        {"test_id": "TC-102", "result": "failed", "severity": "major"},
        {"test_id": "TC-103", "result": "failed", "severity": "minor"},
        {"test_id": "TC-104", "result": "blocked", "severity": "none"},
        {"test_id": "TC-105", "result": "passed", "severity": "none"},
        {"test_id": "TC-106", "result": "not_run", "severity": "none"},
    ],
}
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0276(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED["decision"], "hold_fix_defects")
        self.assertEqual(EXPECTED["pass_rate_percent"], 50.0)
        self.assertEqual(EXPECTED["major_failures"], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_release_and_hold_testing(self):
        facts = {"change_id": "CHG-1", "system_name": "X", "min_pass_percent": 90.0,
                 "max_major_allowed": 0,
                 "tests": [{"test_id": "A-1", "result": "passed", "severity": "none"},
                           {"test_id": "A-2", "result": "not_run", "severity": "none"}]}
        self.assertEqual(ans.answer(facts)["decision"], "hold_finish_testing")
        facts["tests"][1]["result"] = "passed"
        self.assertEqual(ans.answer(facts)["decision"], "release")

    def test_wrong_outputs_fail(self):
        bad = []
        d = json.loads(json.dumps(EXPECTED)); del d["decision"]; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["change_id"] = "x"; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["passed_count"] = "2"; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["pass_rate_percent"] = 50.1; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["decision"] = "release"; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["test_actions"][1]["action"] = "accept"; bad.append(json.dumps(d))
        d = json.loads(json.dumps(EXPECTED)); d["test_actions"][0]["test_id"] = "TC-10"; bad.append(json.dumps(d))
        bad.append(json.dumps(EXPECTED) + " done")
        bad.append("")
        for b in bad:
            self.assertTrue(check.check_grade(CASE, b), b)


if __name__ == "__main__":
    unittest.main()
