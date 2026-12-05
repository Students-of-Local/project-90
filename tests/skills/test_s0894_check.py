import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0894" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0894_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "report_id": "IR-7731",
    "overall_status": "mixed",
    "corroborating_sources": 3,
    "claims": [
        {"claim_id": "C1", "status": "validated", "source_id": "S-204"},
        {"claim_id": "C2", "status": "contradicted", "source_id": "S-118"},
    ],
}
CASE = {"input": "Report IR-7731 ...", "expected": EXPECTED}


class TestS0894Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_string_count_fails(self):
        bad = dict(EXPECTED, corroborating_sources="3")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["claims"][1]["status"] = "validated"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
