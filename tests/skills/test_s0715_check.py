import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0715" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0715_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Event: Regional 100m Final. Ana Ruiz ran 10.52. Bo Lin ran 10.61.",
    "expected": {
        "event": "Regional 100m Final",
        "results": [
            {"rank": 1, "competitor": "Ana Ruiz", "score": 10.52},
            {"rank": 2, "competitor": "Bo Lin", "score": 10.61},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0715Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_string_score_fails(self):
        bad = json.dumps({"event": "Regional 100m Final", "results": [
            {"rank": 1, "competitor": "Ana Ruiz", "score": "10.52"},
            {"rank": 2, "competitor": "Bo Lin", "score": 10.61}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_rank_order_fails(self):
        bad = json.dumps({"event": "Regional 100m Final", "results": [
            {"rank": 2, "competitor": "Ana Ruiz", "score": 10.52},
            {"rank": 1, "competitor": "Bo Lin", "score": 10.61}]})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_changed_name_fails(self):
        bad = GOOD.replace("Ana Ruiz", "Ana Ruis")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
