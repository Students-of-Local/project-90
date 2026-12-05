import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0894" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0894_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "unused",
    "expected": {
        "report_id": "IR-2291",
        "overall_status": "partially_validated",
        "claims": [
            {"claim_id": "C1", "status": "corroborated", "supporting_source_count": 1, "contradicting_source_count": 0},
            {"claim_id": "C2", "status": "contradicted", "supporting_source_count": 0, "contradicting_source_count": 1},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0894Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["claims"][1]["status"] = "corroborated"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_type_fails(self):
        bad = json.loads(GOOD)
        bad["claims"][0]["supporting_source_count"] = "1"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_claim_fails(self):
        bad = json.loads(GOOD)
        bad["claims"].pop()
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(chk.check_runtime("unused", "not json"))


if __name__ == "__main__":
    unittest.main()
