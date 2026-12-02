import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0927" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site": "Northgate Middle School",
    "approval_limit": 500,
    "items": [
        {"item": "Floor Cleaner Concentrate", "kind": "supply", "on_hand": 6, "damaged": 1, "on_order": 0,
         "par_level": 24, "reorder_point": 10, "pack_size": 6, "case_price": 38.5},
        {"item": "Mop Heads", "kind": "supply", "on_hand": 14, "damaged": 0, "on_order": 0,
         "par_level": 20, "reorder_point": 8, "pack_size": 12, "case_price": 27.0},
        {"item": "Wet/Dry Vacuum", "kind": "equipment", "on_hand": 2, "damaged": 2, "on_order": 0,
         "par_level": 2, "reorder_point": 1, "pack_size": 1, "case_price": 189.99},
    ],
}

INPUT = (
    "Northgate Middle School - closet count\nApproval limit: $500.00\n"
    "Floor Cleaner Concentrate | supply | 6 | 1 | 0 | 24 | 10 | 6 | 38.50\n"
    "Mop Heads | supply | 14 | 0 | 0 | 20 | 8 | 12 | 27.00\n"
    "Wet/Dry Vacuum | equipment | 2 | 2 | 0 | 2 | 1 | 1 | 189.99\n"
)


class TestS0927(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["items"][0]["packs"], 4)
        self.assertEqual(e["items"][1]["decision"], "hold")
        self.assertEqual(e["items"][2]["priority"], "urgent")
        self.assertEqual(e["total_cost"], 533.98)
        self.assertEqual(e["approval"], "needs_approval")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        d = json.loads(self.good)
        del d["approval"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_text_x(self):
        d = json.loads(self.good)
        d["site"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type(self):
        d = json.loads(self.good)
        d["items"][0]["packs"] = "4"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["total_cost"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change(self):
        d = json.loads(self.good)
        d["total_cost"] = 533.97
        d["items"][2]["line_cost"] = 379.97
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_round_down_packs_fails(self):
        d = json.loads(self.good)
        d["items"][0]["packs"] = 3
        d["items"][0]["units"] = 18
        d["items"][0]["line_cost"] = 115.5
        d["total_cost"] = 495.48
        d["approval"] = "no_approval"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered_items_fail(self):
        d = json.loads(self.good)
        d["items"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_hold_with_packs_runtime(self):
        d = json.loads(self.good)
        d["items"][1]["packs"] = 1
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))

    def test_equal_limit_is_no_approval(self):
        facts = json.loads(json.dumps(FACTS))
        facts["approval_limit"] = 533.98
        self.assertEqual(ans.answer(facts)["approval"], "no_approval")


if __name__ == "__main__":
    unittest.main()
