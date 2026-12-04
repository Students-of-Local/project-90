import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s1211" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1211_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Order PO-30158. Postcard, 4 x 6 in. Trifold Brochure, 8.5 x 11 in.",
    "expected": {
        "order_id": "PO-30158",
        "items": [
            {"item_type": "Postcard", "item_size": "4 x 6 in"},
            {"item_type": "Trifold Brochure", "item_size": "8.5 x 11 in"},
        ],
    },
}


class TestS1211Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_fenced_output_fails(self):
        out = "```json\n" + json.dumps(CASE["expected"]) + "\n```"
        self.assertTrue(check.check_grade(CASE, out))

    def test_wrong_size_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["items"][0]["item_size"] = "4x6 in"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = {"order_id": "PO-30158", "items": CASE["expected"]["items"][:1]}
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_order_id_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["order_id"] = "po-30158"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
