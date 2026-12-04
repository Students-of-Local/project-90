import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0345_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Log: source FS-NORTH-01 to VAULT-B2, result completed, last run 2026-03-14 02:10.",
    "expected": {
        "source": "FS-NORTH-01",
        "destination": "VAULT-B2",
        "status": "success",
        "last_run": "2026-03-14T02:10:00Z",
    },
}


class TestS0345(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="failed")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_lowercase_source_fails(self):
        bad = dict(CASE["expected"], source="fs-north-01")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_timestamp_fails(self):
        bad = dict(CASE["expected"], last_run="2026-03-14 02:10")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
