import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1211" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1211_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Order 4471. Print and mail: Postcard, 6 x 9 in, 12000 pieces. Envelope, 9 x 12 in, 3000 pieces.",
    "expected": {"items": [{"item_type": "postcard", "size": "6 x 9 in"}, {"item_type": "envelope", "size": "9 x 12 in"}]},
}


class TestS1211(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(chk.check_grade(CASE, out), [])

    def test_wrong_size_fails(self):
        bad = {"items": [{"item_type": "postcard", "size": "6x9 in"}, {"item_type": "envelope", "size": "9 x 12 in"}]}
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_item_fails(self):
        bad = {"items": [{"item_type": "postcard", "size": "6 x 9 in"}]}
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
