import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Program: Harbor Supply Co Continuity. Period: FY2025 Q3.",
    "expected": {
        "program": "Harbor Supply Co Continuity",
        "period": "FY2025 Q3",
        "results": [
            {"objective": "Recovery drill completion", "kind": "operational", "target": 12, "actual": 14, "variance": 2, "status": "exceeded"},
            {"objective": "Recovery cost ceiling", "kind": "financial", "target": 233000, "actual": 241500, "variance": 8500, "status": "missed"},
        ],
    },
}


class TestS0170Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_variance_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["results"][1]["variance"] = 8000
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["results"][0]["target"] = "12"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["results"][0]["status"] = "met"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
