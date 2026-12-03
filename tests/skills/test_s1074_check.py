import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1074" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1074_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "transfer_reference": "TR-40213",
    "transfer_date": "2026-03-14",
    "source_location": "Harbor Store",
    "destination_location": "Cedar Room",
    "movement_status": "completed",
    "lines": [{"item_name": "Copy Paper Ream", "item_code": "SKU-0421", "quantity": 12, "line_value": 54.0}],
    "total_quantity": 12,
    "total_value": 54.0,
}
CASE = {"input": "x", "expected": GOOD}


class TestS1074(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime("x", "```json\n{}\n```"))

    def test_wrong_total_fails(self):
        bad = dict(GOOD, total_value=99.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(GOOD, movement_status="posted")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in GOOD.items() if k != "total_quantity"}
        self.assertTrue(check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
