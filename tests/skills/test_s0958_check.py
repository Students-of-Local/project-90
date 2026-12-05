import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0958" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0958_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Store: Harbor Supply Co",
    "expected": {
        "store": "Harbor Supply Co",
        "purchases": {"count": 1, "total": 1200.5},
        "sales": {"count": 1, "total": 180},
        "requisitions": {"count": 1, "total": 54},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0958(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_store_fails(self):
        bad = json.loads(GOOD)
        bad["store"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_count_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["sales"]["count"] = "1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_total_changed_fails(self):
        bad = json.loads(GOOD)
        bad["requisitions"]["total"] = 55
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
