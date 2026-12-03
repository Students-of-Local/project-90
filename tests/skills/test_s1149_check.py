import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1149" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1149_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Drawer 3: assigned 5,000, counted 5,120.",
    "expected": {
        "deposit_total": 120.0,
        "drawers": [{"drawer": "Drawer 3", "assigned": 5000.0, "counted": 5120.0, "deposit": 120.0, "status": "over"}],
    },
}


class TestS1149(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"])
        bad["drawers"] = [dict(bad["drawers"][0], status="short")]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], deposit_total=121.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_grade(CASE, "Drawer 3 over by 120"))


if __name__ == "__main__":
    unittest.main()
