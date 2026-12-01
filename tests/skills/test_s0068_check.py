import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0068" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0068_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Store 14 Riverside, March 2024. Exceptions: 120.50 resolved, 45.00 open. Threshold 200.00.",
    "expected": {
        "store": "Store 14 Riverside",
        "period": "March 2024",
        "exception_count": 2,
        "discrepancy_total": 165.5,
        "adherence": "adherent",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0068Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_adherence_fails(self):
        bad = json.dumps({**CASE["expected"], "adherence": "non_adherent"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_count_type_fails(self):
        bad = json.dumps({**CASE["expected"], "exception_count": "2"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "notes": "x"})
        self.assertTrue(chk.check_runtime(CASE["input"], bad))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
