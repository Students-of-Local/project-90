import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0412" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0412_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "site Ferrin Site, today 2026-03-01, PSU-0417 interval 90 last 2026-01-10",
    "expected": {
        "site": "Ferrin Site",
        "report_date": "2026-03-01",
        "entries": [
            {"unit_id": "PSU-0417", "next_due": "2026-04-10", "status": "scheduled"}
        ],
    },
}


class TestS0412Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"])
        bad["entries"] = [{"unit_id": "PSU-0417", "next_due": "2026-04-10", "status": "due"}]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(CASE["expected"])
        bad["entries"] = [{"unit_id": "PSU-0417", "next_due": "2026-04-11", "status": "scheduled"}]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
