import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2] / "skills" / "doc-find"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("doc_find_check", _SKILL / "scripts" / "check.py")
render = _load("doc_find_render", _SKILL / "scripts" / "render.py")

A_TEXT = "renewal notice period applies\nother text here\n"
B_TEXT = "notice of renewal\n"
C_TEXT = "nothing relevant\n"

# N=3 documents. idf(renewal)=idf(notice)=ln(2), idf(period)=ln(2.5).
# a.md line 1: 0.693147 + 0.693147 + 0.916291 = 2.302585, + 2.0 phrase bonus = 4.302585
# b.md line 1: 0.693147 + 0.693147 = 1.386294
EXPECTED = {
    "hits": [
        {
            "file": "a.md",
            "line": 1,
            "score": 4.302585,
            "snippet": "renewal notice period applies",
        },
        {"file": "b.md", "line": 1, "score": 1.386294, "snippet": "notice of renewal"},
    ],
    "searched": 3,
    "query_terms": ["renewal", "notice", "period"],
}


class DocFindCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="doc-find-test-"))
        self.root = self.tmp / "corpus"
        (self.root / "sub").mkdir(parents=True)
        (self.root / "a.md").write_text(A_TEXT, encoding="utf-8")
        (self.root / "b.md").write_text(B_TEXT, encoding="utf-8")
        (self.root / "sub" / "c.md").write_text(C_TEXT, encoding="utf-8")
        self.input_obj = {
            "root": str(self.root),
            "query": "renewal notice period",
            "glob": "**/*.md",
            "limit": 5,
        }
        self.input_text = json.dumps(self.input_obj)
        self.case = {"input": self.input_text, "expected": EXPECTED}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def output(self, hits, searched=3, terms=None):
        return json.dumps(
            {
                "hits": hits,
                "searched": searched,
                "query_terms": terms or ["renewal", "notice", "period"],
            }
        )

    # --- positive paths -------------------------------------------------
    def test_renderer_and_grader_agree_on_valid_answer(self):
        card = {
            "root": str(self.root),
            "query": "renewal notice period",
            "glob": "**/*.md",
            "limit": 5,
            "query_terms": ["renewal", "notice", "period"],
        }
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered), EXPECTED)
        self.assertEqual(check.check_runtime(self.input_text, rendered), [])
        self.assertEqual(check.check_grade(self.case, rendered), [])

    def test_nested_file_is_searched(self):
        query = "nothing relevant"
        payload = {
            "root": str(self.root),
            "query": query,
            "glob": "**/*.md",
            "limit": 5,
        }
        card = {**payload, "query_terms": ["nothing", "relevant"]}
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        data = json.loads(rendered)
        self.assertEqual(data["hits"][0]["file"], "sub/c.md")
        self.assertEqual(data["searched"], 3)

    def test_no_hit_returns_empty_list(self):
        payload = {
            "root": str(self.root),
            "query": "zebra",
            "glob": "**/*.md",
            "limit": 5,
        }
        card = {**payload, "query_terms": ["zebra"]}
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(
            json.loads(rendered), {"hits": [], "searched": 3, "query_terms": ["zebra"]}
        )

    def test_case_and_punctuation_are_ignored(self):
        card = {
            "root": str(self.root),
            "query": "RENEWAL, notice!",
            "glob": "*.md",
            "limit": 5,
            "query_terms": ["renewal", "notice"],
        }
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        data = json.loads(rendered)
        self.assertEqual(data["hits"][0]["file"], "a.md")
        self.assertEqual(data["searched"], 2)

    # --- negatives ------------------------------------------------------
    def test_path_traversal_is_rejected(self):
        bad = [{"file": "../outside.md", "line": 1, "score": 1.0, "snippet": "x"}]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(any(".." in line for line in fixes), fixes)

    def test_hit_outside_root_is_rejected(self):
        outside = self.tmp / "outside.md"
        outside.write_text("renewal notice period applies\n", encoding="utf-8")
        bad = [
            {
                "file": "../outside.md",
                "line": 1,
                "score": 1.0,
                "snippet": "renewal notice period applies",
            }
        ]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(fixes)

    def test_symlinked_hit_is_rejected(self):
        outside = self.tmp / "outside.md"
        outside.write_text("renewal notice period applies\n", encoding="utf-8")
        os.symlink(outside, self.root / "link.md")
        bad = [
            {
                "file": "link.md",
                "line": 1,
                "score": 1.0,
                "snippet": "renewal notice period applies",
            }
        ]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(any("symlink" in line.lower() for line in fixes), fixes)

    def test_wrong_line_number_is_rejected(self):
        bad = [
            {
                "file": "a.md",
                "line": 99,
                "score": 1.0,
                "snippet": "renewal notice period applies",
            }
        ]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(fixes)

    def test_invented_snippet_is_rejected(self):
        bad = [
            {
                "file": "a.md",
                "line": 1,
                "score": 1.0,
                "snippet": "renewal notice period is required",
            }
        ]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(any("snippet" in line for line in fixes), fixes)

    def test_increasing_scores_are_rejected(self):
        bad = [
            {
                "file": "b.md",
                "line": 1,
                "score": 1.386294,
                "snippet": "notice of renewal",
            },
            {
                "file": "a.md",
                "line": 1,
                "score": 4.302585,
                "snippet": "renewal notice period applies",
            },
        ]
        fixes = check.check_runtime(self.input_text, self.output(bad))
        self.assertTrue(
            any("higher than the previous" in line for line in fixes), fixes
        )

    def test_limit_is_enforced(self):
        payload = {
            "root": str(self.root),
            "query": "renewal notice period",
            "glob": "**/*.md",
            "limit": 1,
        }
        bad = EXPECTED["hits"]
        fixes = check.check_runtime(json.dumps(payload), self.output(bad))
        self.assertTrue(any("limit" in line for line in fixes), fixes)

    def test_missing_query_term_is_rejected(self):
        fixes = check.check_runtime(
            self.input_text, self.output(EXPECTED["hits"], terms=["renewal", "period"])
        )
        self.assertTrue(
            any("content word of the query" in line for line in fixes), fixes
        )

    # --- grade-only negatives ------------------------------------------
    def test_plausible_wrong_score_fails_grade(self):
        bad = [dict(EXPECTED["hits"][0], score=4.0), EXPECTED["hits"][1]]
        self.assertEqual(check.check_runtime(self.input_text, self.output(bad)), [])
        self.assertTrue(check.check_grade(self.case, self.output(bad)))

    def test_wrong_top_hit_fails_grade(self):
        # Two identical files tie on score, so only path order decides the top hit.
        line = "quartz ledger entry"
        (self.root / "x.md").write_text(line + "\n", encoding="utf-8")
        (self.root / "y.md").write_text(line + "\n", encoding="utf-8")
        payload = {
            "root": str(self.root),
            "query": "quartz ledger",
            "glob": "*.md",
            "limit": 2,
        }
        expected = {
            "hits": [
                {"file": "x.md", "line": 1, "score": 1.0, "snippet": line},
                {"file": "y.md", "line": 1, "score": 1.0, "snippet": line},
            ],
            "searched": 4,
            "query_terms": ["quartz", "ledger"],
        }
        case = {"input": json.dumps(payload), "expected": expected}
        bad = [expected["hits"][1], expected["hits"][0]]
        out = json.dumps(
            {"hits": bad, "searched": 4, "query_terms": ["quartz", "ledger"]}
        )
        self.assertEqual(check.check_runtime(case["input"], out), [])
        self.assertTrue(check.check_grade(case, out))

    def test_fenced_output_is_rejected(self):
        fenced = "```json\n" + self.output(EXPECTED["hits"]) + "\n```"
        self.assertTrue(check.check_runtime(self.input_text, fenced))

    def test_extra_output_key_is_rejected(self):
        data = json.loads(self.output(EXPECTED["hits"]))
        data["notes"] = "ranked by score"
        self.assertTrue(check.check_runtime(self.input_text, json.dumps(data)))


if __name__ == "__main__":
    unittest.main()
