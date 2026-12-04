import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "depot": "Quillon Depot",
    "records": [
        {"shipment_id": "SH-40213", "status": "received", "maintenance_action": "close_record"},
        {"shipment_id": "SH-40215", "status": "lost", "maintenance_action": "open_claim"},
    ],
    "breaches": 1,
    "total_weight_kg": 1620.75,
}
CASE = {"input": "packet", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0158Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_breach_count_fails(self):
        bad = dict(EXPECTED, breaches=0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_breach_count_fails(self):
        bad = dict(EXPECTED, breaches="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_weight_fails(self):
        bad = dict(EXPECTED, total_weight_kg=1620.7)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_action_fails(self):
        bad = json.loads(GOOD)
        bad["records"][1]["maintenance_action"] = "close_record"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_enum_fails_runtime(self):
        bad = json.loads(GOOD)
        bad["records"][0]["status"] = "delivered"
        self.assertTrue(check_runtime("packet", json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
