import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0218_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "project": "Riverside Depot Upgrade",
    "milestones": [
        {"milestone": "Design sign-off", "status": "late", "days_variance": 3, "deliverables_complete": 4, "deliverables_total": 5},
        {"milestone": "Site survey", "status": "on_time", "days_variance": 0, "deliverables_complete": 3, "deliverables_total": 3},
    ],
}
CASE = {"input": "unused", "expected": EXPECTED}


class TestS0218Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["milestones"][0]["status"] = "on_time"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_variance_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["milestones"][0]["days_variance"] = "3"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["note"] = "x"
        self.assertTrue(check_runtime(None, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
