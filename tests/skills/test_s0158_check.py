import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE_INPUT = {"policy": {"extended_retention_min_days": 365}, "records": [
    {"shipment_id": "SH-1042", "event": "delivered", "age_days": 400},
    {"shipment_id": "SH-2088", "event": "exception", "age_days": 30},
]}
EXPECTED = {"records": [
    {"shipment_id": "SH-1042", "status": "delivered", "retention_class": "extended", "needs_review": False},
    {"shipment_id": "SH-2088", "status": "exception", "retention_class": "standard", "needs_review": True},
]}
CASE = {"input": CASE_INPUT, "expected": EXPECTED}


class TestS0158Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_retention_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][1]["retention_class"] = "extended"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_needs_review_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][0]["needs_review"] = "false"
        self.assertTrue(check_runtime(CASE_INPUT, json.dumps(bad)))

    def test_extra_prose_fails(self):
        self.assertTrue(check_runtime(CASE_INPUT, "Here you go: " + json.dumps(EXPECTED)))


if __name__ == "__main__":
    unittest.main()
