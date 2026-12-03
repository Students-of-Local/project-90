import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0345_check", _path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Job: Nightly-Core-01 target NAS-Vault-2",
    "expected": {
        "job_name": "Nightly-Core-01",
        "target": "NAS-Vault-2",
        "sources": [
            {"system": "FILE-SRV-04", "status": "success", "size_gb": 120.5},
            {"system": "MAIL-01", "status": "failed", "size_gb": 0.0},
        ],
        "total_gb": 120.5,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0345Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_bad_status_fails(self):
        bad = json.loads(GOOD)
        bad["sources"][0]["status"] = "ok"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_gb"] = 121.5
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
