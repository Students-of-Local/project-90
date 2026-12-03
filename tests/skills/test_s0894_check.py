import importlib.util
import json
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "skills" / "s0894" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0894_check", CHECK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Report RPT-1032. Claim C1: 2 corroborating, 0 contradicting. Claim C2: 0 corroborating, 1 contradicting.",
    "expected": {
        "report_id": "RPT-1032",
        "overall_status": "partially_validated",
        "claims": [
            {"claim_id": "C1", "status": "confirmed", "corroborating_sources": 2},
            {"claim_id": "C2", "status": "contradicted", "corroborating_sources": 0},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0894(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["claims"][0]["status"] = "unverified"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_overall_fails(self):
        bad = json.loads(GOOD)
        bad["overall_status"] = "validated"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(GOOD)
        bad["claims"][0]["corroborating_sources"] = "2"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
