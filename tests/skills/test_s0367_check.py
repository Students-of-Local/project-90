import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0367" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0367_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "engagement": "Harbor Supply Co External",
    "total": 2,
    "counts": {"critical": 1, "high": 0, "medium": 0, "low": 1, "informational": 0},
    "entries": [
        {"id": "PT-010", "host": "web.harbor.example", "title": "SQL injection in login", "severity": "critical", "status": "open"},
        {"id": "PT-011", "host": "web.harbor.example", "title": "Missing HSTS header", "severity": "low", "status": "remediated"},
    ],
}
CASE = {"input": "Engagement: Harbor Supply Co External ...", "expected": EXPECTED}


class TestS0367Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])
        self.assertEqual(check_runtime(CASE["input"], out), [])

    def test_wrong_severity_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["severity"] = "high"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["counts"]["critical"] = 0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_entry_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_invalid_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "  "))


if __name__ == "__main__":
    unittest.main()
