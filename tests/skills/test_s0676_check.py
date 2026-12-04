import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0676" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "assignment_topic": "ethics",
    "earliest_year": 1990,
    "items": [
        {"author_surname": "Mill", "title": "Utilitarianism", "year": 1863, "topic": "ethics", "work_kind": "primary_text", "medium": "book", "availability": "open_access"},
        {"author_surname": "Hursthouse", "title": "On Virtue Ethics", "year": 1999, "topic": "ethics", "work_kind": "scholarly_study", "medium": "book", "availability": "in_library"},
        {"author_surname": "Ayer", "title": "Language, Truth and Logic", "year": 1936, "topic": "metaphysics", "work_kind": "primary_text", "medium": "book", "availability": "in_library"},
        {"author_surname": "Foot", "title": "Moral Beliefs", "year": 1958, "topic": "ethics", "work_kind": "scholarly_study", "medium": "journal_article", "availability": "in_library"},
        {"author_surname": "Quill", "title": "Ethics Blog Digest", "year": 2015, "topic": "ethics", "work_kind": "scholarly_study", "medium": "web_page", "availability": "open_access"},
        {"author_surname": "Kant", "title": "Groundwork", "year": 1785, "topic": "ethics", "work_kind": "primary_text", "medium": "book", "availability": "unavailable"},
    ],
}


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": "packet", "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        reasons = [i["reason"] for i in self.exp["items"]]
        self.assertEqual(reasons, ["ok", "ok", "wrong_topic", "too_old", "web_source", "unavailable"])
        self.assertEqual([i["position"] for i in self.exp["items"]], [2, 1, 0, 0, 0, 0])
        self.assertEqual(self.exp["included_count"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_wrong_reason(self):
        bad = json.loads(self.good)
        bad["items"][3]["reason"] = "unavailable"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_swapped_positions(self):
        bad = json.loads(self.good)
        bad["items"][0]["position"] = 1
        bad["items"][1]["position"] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_title_changed(self):
        bad = json.loads(self.good)
        bad["items"][0]["title"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = json.loads(self.good)
        bad["included_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["included_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(self.good)
        del bad["items"][0]["section"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        del bad["included_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_item(self):
        bad = json.loads(self.good)
        bad["items"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_primary_old_is_ok(self):
        self.assertEqual(self.exp["items"][0]["section"], "primary")


if __name__ == "__main__":
    unittest.main()
