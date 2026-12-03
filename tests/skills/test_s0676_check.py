import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0676" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0676_" + name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "unit_topic": "ethics",
    "course_level": "introductory",
    "max_pages": 120,
    "earliest_year": 2000,
    "sources": [
        {"author": "Aristotle", "title": "Nicomachean Ethics, Book II", "year": 1998, "pages": 40, "kind": "primary_source", "topic": "ethics", "level": "all_levels", "availability": "available"},
        {"author": "Singer", "title": "Practical Ethics", "year": 2011, "pages": 150, "kind": "secondary_source", "topic": "ethics", "level": "introductory", "availability": "available"},
        {"author": "Blackburn", "title": "Being Good", "year": 2000, "pages": 120, "kind": "secondary_source", "topic": "ethics", "level": "introductory", "availability": "available"},
        {"author": "Becker", "title": "Encyclopedia of Ethics", "year": 1992, "pages": 30, "kind": "reference_work", "topic": "ethics", "level": "all_levels", "availability": "available"},
        {"author": "Mill", "title": "Utilitarianism", "year": 1863, "pages": 64, "kind": "primary_source", "topic": "ethics", "level": "introductory", "availability": "unavailable"},
        {"author": "Lowe", "title": "The Possibility of Metaphysics", "year": 1998, "pages": 80, "kind": "secondary_source", "topic": "metaphysics", "level": "advanced", "availability": "available"},
    ],
}
INPUT = "\n".join(["Unit: Ethics"] + [s["author"] + " | " + s["title"] for s in FACTS["sources"]])


class S0676Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def run_grade(self, obj):
        text = obj if isinstance(obj, str) else json.dumps(obj)
        return check.check_grade(self.case, text)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["included_count"], 3)
        reasons = [x["reason"] for x in e["entries"]]
        self.assertEqual(reasons, ["ok", "too_long", "ok", "ok", "unavailable", "wrong_topic"])
        self.assertEqual([x["order"] for x in e["entries"]], [1, 0, 2, 3, 0, 0])

    def test_valid_passes(self):
        self.assertEqual(self.run_grade(self.expected), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        self.assertEqual(self.run_grade("```json\n" + json.dumps(self.expected) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(self.run_grade(""))

    def test_junk_fails(self):
        self.assertTrue(self.run_grade(json.dumps(self.expected) + " junk"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["entries"][0]["reason"]
        self.assertTrue(self.run_grade(bad))
        bad = copy.deepcopy(self.expected)
        del bad["included_count"]
        self.assertTrue(self.run_grade(bad))

    def test_wrong_reason_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["reason"] = "too_old"
        self.assertTrue(self.run_grade(bad))

    def test_wrong_order_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["order"], bad["entries"][3]["order"] = 3, 1
        self.assertTrue(self.run_grade(bad))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["included_count"] = "3"
        self.assertTrue(self.run_grade(bad))
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["order"] = True
        self.assertTrue(self.run_grade(bad))

    def test_whole_float_ok(self):
        ok = copy.deepcopy(self.expected)
        ok["included_count"] = 3.0
        self.assertEqual(self.run_grade(ok), [])

    def test_title_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][2]["title"] = "x"
        self.assertTrue(self.run_grade(bad))
        bad = copy.deepcopy(self.expected)
        bad["entries"][2]["title"] = "Being Goo"
        self.assertTrue(self.run_grade(bad))

    def test_inconsistent_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["decision"] = "include"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["included_count"] = 4
        self.assertTrue(self.run_grade(bad))


if __name__ == "__main__":
    unittest.main()
