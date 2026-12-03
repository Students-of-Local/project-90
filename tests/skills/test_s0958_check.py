import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0958" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0958_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Store: Harbor Supply Co\nPO-1041 purchase $250.50\nRC-77 sale $19.99\nRQ-310 requisition $42",
    "expected": {
        "store": "Harbor Supply Co",
        "counts": {"purchase": 1, "sale": 1, "requisition": 1},
        "totals": {"purchase": 250.5, "sale": 19.99, "requisition": 42},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0958Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"])
        bad["counts"] = {"purchase": 2, "sale": 1, "requisition": 1}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["totals"]["sale"] = "19.99"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_store_fails(self):
        bad = json.loads(GOOD)
        bad["store"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
