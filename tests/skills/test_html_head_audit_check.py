import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "html-head-audit" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "html_head_audit_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

HTML = (
    "<!DOCTYPE html><html><head>"
    "<title>  Alderwood   Kitchen  </title>"
    '<meta name="description" content="Walnut and maple cutting boards.">'
    '<link rel="canonical" href="https://alderwood.example/boards">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<meta property="og:title" content="Alderwood Boards">'
    "</head><body>"
    "<h1>Our Boards</h1><h1>Shop All</h1>"
    '<img src="a.jpg" alt="Walnut board"><img src="b.jpg">'
    '<img src="c.jpg" alt="">'
    "</body></html>"
)
EXPECTED = {
    "title": "Alderwood Kitchen",
    "description": "Walnut and maple cutting boards.",
    "canonical": "https://alderwood.example/boards",
    "h1_count": 2,
    "images_missing_alt": 2,
    "has_viewport": True,
    "og_title": "Alderwood Boards",
}

ABSENT_HTML = '<!DOCTYPE html><html><head><meta property="og:title" content="Signal Camp"></head><body><h1>Camp</h1></body></html>'
ABSENT_EXPECTED = {
    "title": None,
    "description": None,
    "canonical": None,
    "h1_count": 1,
    "images_missing_alt": 0,
    "has_viewport": False,
    "og_title": "Signal Camp",
}


def make_case(html=HTML, expected=EXPECTED):
    return {"input": html, "expected": dict(expected)}


class TestHtmlHeadAudit(unittest.TestCase):
    def setUp(self):
        self.case = make_case()
        self.good = dict(EXPECTED)

    def test_valid_passes(self):
        out = json.dumps(self.good)
        self.assertEqual(check_runtime(self.case["input"], out), [])
        self.assertEqual(check_grade(self.case, out), [])

    def test_absent_values_pass(self):
        case = make_case(ABSENT_HTML, ABSENT_EXPECTED)
        self.assertEqual(check_grade(case, json.dumps(ABSENT_EXPECTED)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_fenced_fails(self):
        out = "```json\n" + json.dumps(self.good) + "\n```"
        self.assertTrue(check_grade(self.case, out))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(self.case, json.dumps(self.good) + " done"))

    def test_missing_key_fails(self):
        for key in self.good:
            bad = dict(self.good)
            del bad[key]
            self.assertTrue(check_grade(self.case, json.dumps(bad)), key)

    def test_extra_key_fails(self):
        bad = dict(self.good)
        bad["og_description"] = "extra"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_counts_fail(self):
        for key, value in (
            ("h1_count", 1),
            ("h1_count", 3),
            ("images_missing_alt", 0),
            ("images_missing_alt", 1),
        ):
            bad = dict(self.good)
            bad[key] = value
            self.assertTrue(check_grade(self.case, json.dumps(bad)), (key, value))

    def test_wrong_boolean_fails(self):
        for value in (False, "true", 1):
            bad = dict(self.good)
            bad["has_viewport"] = value
            self.assertTrue(check_grade(self.case, json.dumps(bad)), value)

    def test_wrong_text_fails(self):
        bad = dict(self.good)
        bad["title"] = "Alderwood Boards"  # og:title instead of the title element
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["description"] = "Alderwood Boards"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["canonical"] = "https://alderwood.example/boards/"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_missing_value_must_be_null(self):
        case = make_case(ABSENT_HTML, ABSENT_EXPECTED)
        bad = dict(ABSENT_EXPECTED)
        bad["title"] = ""
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(ABSENT_EXPECTED)
        bad["canonical"] = "null"
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_wrong_types_fail(self):
        for key, value in (
            ("h1_count", "2"),
            ("h1_count", 2.0),
            ("images_missing_alt", True),
            ("title", 123),
            ("og_title", ["Alderwood Boards"]),
        ):
            bad = dict(self.good)
            bad[key] = value
            self.assertTrue(check_grade(self.case, json.dumps(bad)), (key, value))

    def test_whitespace_must_collapse(self):
        bad = dict(self.good)
        bad["title"] = " Alderwood  Kitchen "
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_ungrounded_text_fails(self):
        bad = dict(self.good)
        bad["og_title"] = "Alderwood Kitchens"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
