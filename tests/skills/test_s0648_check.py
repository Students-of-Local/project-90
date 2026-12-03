import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0648" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "course_code": "POLS 340",
    "unit_topic": "federalism",
    "min_year": 2005,
    "max_pages": 400,
    "records": [
        {"title": "Dividing Power: Federal Bargains in Africa", "author_surname": "Okafor", "year": 2012, "pages": 288, "source_type": "book", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "Fiscal Federalism Revisited", "author_surname": "Lindqvist", "year": 2019, "pages": 34, "source_type": "journal_article", "subject": "federalism", "peer_reviewed": "yes"},
        {"title": "Voting Rules and Party Systems", "author_surname": "Brandt", "year": 2015, "pages": 28, "source_type": "journal_article", "subject": "electoral_systems", "peer_reviewed": "yes"},
        {"title": "Dividing Power: Federal Bargains in Africa", "author_surname": "Okafor", "year": 2012, "pages": 288, "source_type": "book", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "Governing Together", "author_surname": "Hale", "year": 1998, "pages": 310, "source_type": "book", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "Federal Politics Today", "author_surname": "Tran", "year": 2021, "pages": 520, "source_type": "textbook", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "State Capacity and Transfers", "author_surname": "Mireles", "year": 2020, "pages": 41, "source_type": "working_paper", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "Unrefereed Notes on Transfers", "author_surname": "Zane", "year": 2018, "pages": 12, "source_type": "journal_article", "subject": "federalism", "peer_reviewed": "no"},
        {"title": "Huge Federal Atlas", "author_surname": "Abel", "year": 2010, "pages": 650, "source_type": "government_report", "subject": "federalism", "peer_reviewed": "no"},
    ],
}

INPUT = (
    "MEMO: POLS 340 Comparative Politics, Unit 4. Topic: federalism. 2005 or later, max 400 pages.\n"
    + "\n".join("%d. %s | %s" % (i + 1, r["author_surname"], r["title"]) for i, r in enumerate(FACTS["records"]))
)


class TestS0648(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        decs = [i["decision"] for i in self.expected["items"]]
        self.assertEqual(decs, ["include", "include", "off_topic", "duplicate", "too_old",
                                "wrong_type", "include", "not_refereed", "too_long"])
        self.assertEqual([i["position"] for i in self.expected["items"]], [3, 1, 0, 0, 0, 0, 2, 0, 0])
        self.assertEqual(self.expected["total_pages"], 363)
        self.assertEqual(self.expected["included_count"], 3)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        fenced = "```json\n" + json.dumps(self.expected) + "\n```"
        self.assertEqual(check.check_grade(self.case, fenced), [])

    def test_float_whole_ok(self):
        e = copy.deepcopy(self.expected)
        e["total_pages"] = 363.0
        self.assertEqual(check.check_grade(self.case, json.dumps(e)), [])

    def test_bad_outputs_fail(self):
        bad = []
        e = copy.deepcopy(self.expected); del e["total_pages"]; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["course_code"] = "x"; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["total_pages"] = "363"; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["total_pages"] = 364; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["items"][0]["decision"] = "too_long"; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["items"][1]["position"], e["items"][6]["position"] = 2, 1; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["items"][0]["title"] = "Dividing Power: Federal Bargains in Africa."; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["items"] = e["items"][:-1]; bad.append(json.dumps(e))
        e = copy.deepcopy(self.expected); e["included_count"] = True; bad.append(json.dumps(e))
        bad.append(json.dumps(self.expected) + " junk")
        bad.append("")
        bad.append("{}")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b[:80])

    def test_runtime_flags_inconsistency(self):
        e = copy.deepcopy(self.expected)
        e["items"][2]["position"] = 4
        self.assertTrue(check.check_runtime(INPUT, json.dumps(e)))


if __name__ == "__main__":
    unittest.main()
