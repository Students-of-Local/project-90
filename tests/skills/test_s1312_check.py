import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1312" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1312_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Asset MX-2214, model Lumen 400. 2025-03-22: replaced detector board, cost 1,450.50.",
    "expected": {
        "asset_tag": "MX-2214",
        "model": "Lumen 400",
        "records": [
            {"date": "2025-03-22", "kind": "repair", "description": "replaced detector board", "cost_usd": 1450.5}
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1312Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_invalid_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_wrong_kind_fails(self):
        bad = json.loads(GOOD)
        bad["records"][0]["kind"] = "maintenance"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_cost_fails(self):
        bad = json.loads(GOOD)
        bad["records"][0]["cost_usd"] = 1450.51
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_cost_fails(self):
        bad = json.loads(GOOD)
        bad["records"][0]["cost_usd"] = "1450.5"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_dropped_record_fails(self):
        bad = json.loads(GOOD)
        bad["records"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
