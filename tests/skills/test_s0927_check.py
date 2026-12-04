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

SHEET = (
    "STOCKROOM COUNT SHEET - Eastgate Middle School, custodial closet B\n"
    "Supervisor sign-off needed for any single line over $150.00\n"
    "Trash Liner 33 gal | consumable | 40 | 0 | 200 | 100 per case | $38.50\n"
    "Wet Mop Head | consumable | 6 | 6 | 12 | 6 per pack | $21.00\n"
    "Wet Floor Sign | equipment | 3 | 0 | 8 | each | $14.25\n"
    "Backpack Vacuum | equipment | 1 | 0 | 2 | each | $389.00\n"
)

FACTS = {
    "site": "Eastgate Middle School",
    "approval_limit": 150,
    "items": [
        {"item": "Trash Liner 33 gal", "kind": "supply", "on_hand": 40, "on_order": 0, "par_level": 200, "pack_size": 100, "pack_price": 38.5},
        {"item": "Wet Mop Head", "kind": "supply", "on_hand": 6, "on_order": 6, "par_level": 12, "pack_size": 6, "pack_price": 21.0},
        {"item": "Wet Floor Sign", "kind": "equipment", "on_hand": 3, "on_order": 0, "par_level": 8, "pack_size": 1, "pack_price": 14.25},
        {"item": "Backpack Vacuum", "kind": "equipment", "on_hand": 1, "on_order": 0, "par_level": 2, "pack_size": 1, "pack_price": 389.0},
    ],
}


class TestS0927(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": SHEET, "expected": self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([l["packs_to_order"] for l in e["lines"]], [2, 0, 5, 1])
        self.assertEqual([l["decision"] for l in e["lines"]], ["order", "no_order", "order", "hold_for_approval"])
        self.assertAlmostEqual(e["total_cost"], 537.25)

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])
        self.assertEqual(check.check_runtime(SHEET, out), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + out + "\n```"), [])

    def test_limit_equal_is_order(self):
        f = json.loads(json.dumps(FACTS))
        f["approval_limit"] = 389
        self.assertEqual(ans.answer(f)["lines"][3]["decision"], "order")

    def test_bad_outputs(self):
        good = self.expected

        def mut(fn):
            d = json.loads(json.dumps(good))
            fn(d)
            return json.dumps(d)

        bads = [
            "",
            "not json",
            json.dumps(good) + " extra",
            mut(lambda d: d.pop("total_cost")),
            mut(lambda d: d.__setitem__("site", "x")),
            mut(lambda d: d.__setitem__("site", "Eastgate Middle Schoo")),
            mut(lambda d: d.__setitem__("total_cost", "537.25")),
            mut(lambda d: d.__setitem__("total_cost", 537.21)),
            mut(lambda d: d["lines"][0].__setitem__("packs_to_order", 1)),
            mut(lambda d: d["lines"][0].__setitem__("packs_to_order", "2")),
            mut(lambda d: d["lines"][0].__setitem__("packs_to_order", 2.5)),
            mut(lambda d: d["lines"][3].__setitem__("decision", "order")),
            mut(lambda d: d["lines"][1].__setitem__("decision", True)),
            mut(lambda d: d["lines"][2].__setitem__("kind", "supply")),
            mut(lambda d: d["lines"][2].__setitem__("item", "wet floor sign")),
            mut(lambda d: d["lines"].pop(1)),
            mut(lambda d: d["lines"].reverse()),
            mut(lambda d: d["lines"][0].__setitem__("extra", 1)),
            mut(lambda d: d.__setitem__("note", "hi")),
        ]
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, bad), bad[:80])


if __name__ == "__main__":
    unittest.main()
