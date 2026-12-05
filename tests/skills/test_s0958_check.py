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
    "input": "Store Harbor Supply Co. ...",
    "expected": {
        "store": "Harbor Supply Co",
        "purchases": {"count": 1, "units": 4, "amount": 52.5},
        "sales": {"count": 1, "units": 2, "amount": 40.0},
        "requisitions": {"count": 1, "units": 6, "amount": 9.0},
    },
}

GOOD = json.dumps(CASE["expected"] | {"store": "Harbor Supply Co"})


class TestS0958(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_count_fails(self):
        bad = json.loads(GOOD)
        bad["sales"]["count"] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["purchases"]["units"] = "4"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_store_case_fails(self):
        bad = json.loads(GOOD)
        bad["store"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
