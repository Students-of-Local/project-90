import copy
import importlib.util
import json
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0315_check", CHECK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

INPUT = (
    "Harbor Supply Co - Release 4 submission packet\n"
    "QA plan: reviewer approval, pass rate of at least 95%, no more than 2 open defects.\n"
    "Inventory Sync Module | Approved | 97.5% | 1\n"
    "Warehouse Dashboard | Conditionally approved | 96% | 0\n"
    "API Test Report | Signed off | 95% | 3\n"
)

EXPECTED = {
    "deliverables": [
        {"name": "Inventory Sync Module", "review_check": "pass", "defect_check": "pass", "pass_rate_check": "pass", "decision": "submit"},
        {"name": "Warehouse Dashboard", "review_check": "fail", "defect_check": "pass", "pass_rate_check": "pass", "decision": "hold"},
        {"name": "API Test Report", "review_check": "pass", "defect_check": "fail", "pass_rate_check": "pass", "decision": "hold"},
    ],
    "submit_count": 1,
    "hold_count": 2,
    "package": "partial_package",
}

CASE = {"input": INPUT, "expected": EXPECTED}


class S0315Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        out = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " junk"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["package"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["deliverables"][0]["name"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_name_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["deliverables"][0]["name"] = "Inventory Sync Modulf"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_conditional_treated_as_approved_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["deliverables"][1]["review_check"] = "pass"
        bad["deliverables"][1]["decision"] = "submit"
        bad["submit_count"] = 2
        bad["hold_count"] = 1
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["submit_count"] = "1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad2 = copy.deepcopy(EXPECTED)
        bad2["submit_count"] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad2)))

    def test_inconsistent_decision_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["deliverables"][2]["decision"] = "submit"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["deliverables"] = list(reversed(bad["deliverables"]))
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_package_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["package"] = "full_package"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
