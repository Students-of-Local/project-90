import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1374" / "scripts"


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, ROOT / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s1374_check", "check.py")
ans = _load("s1374_answer", "answer.py")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "job_name": "Harbor Supply Co Spring Flyer",
    "page_depth_pt": 600,
    "gap_pt": 12,
    "leading_add_pt": 2,
    "blocks": [
        {"name": "Headline", "text": "Spring Sale Starts Friday", "lines": 2, "size_pt": 36, "change": "enlarge", "delta_pt": 4},
        {"name": "Intro", "text": "Everything in store is marked down", "lines": 5, "size_pt": 11, "change": "keep", "delta_pt": 0},
        {"name": "Price List", "text": "Rakes 12 Shovels 15", "lines": 14, "size_pt": 10, "change": "reduce", "delta_pt": 1},
        {"name": "Sidebar Tips", "text": "Oil blades twice a year", "lines": 20, "size_pt": 12, "change": "enlarge", "delta_pt": 2},
        {"name": "Footer", "text": "Open daily 9 to 5", "lines": 2, "size_pt": 9, "change": "keep", "delta_pt": 0},
    ],
}

INPUT = (
    "JOB TICKET: Harbor Supply Co Spring Flyer\n"
    "Page text depth: 600 pt. Space between blocks: 12 pt. Leading = size + 2 pt.\n"
    "Block | Copy | Lines | Size | Size change\n"
    "Headline | Spring Sale Starts Friday | 2 | 36 pt | enlarge by 4 pt\n"
    "Intro | Everything in store is marked down | 5 | 11 pt | keep (0 pt)\n"
    "Price List | Rakes 12 Shovels 15 | 14 | 10 pt | reduce by 1 pt\n"
    "Sidebar Tips | Oil blades twice a year | 20 | 12 pt | enlarge by 2 pt\n"
    "Footer | Open daily 9 to 5 | 2 | 9 pt | keep (0 pt)\n"
)


class TestS1374(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([b["y_pt"] for b in e["blocks"]], [0, 96, 173, 0, 332])
        self.assertEqual([b["page"] for b in e["blocks"]], [1, 1, 1, 2, 2])
        self.assertEqual([b["new_size_pt"] for b in e["blocks"]], [40, 11, 9, 14, 9])
        self.assertEqual([b["leading_pt"] for b in e["blocks"]], [42, 13, 11, 16, 11])
        self.assertEqual(e["pages_used"], 2)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_wrong_y(self):
        bad = json.loads(self.good)
        bad["blocks"][2]["y_pt"] = 174
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_size(self):
        bad = json.loads(self.good)
        bad["blocks"][0]["new_size_pt"] = 32
        bad["blocks"][0]["leading_pt"] = 34
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_dropped_key(self):
        bad = json.loads(self.good)
        del bad["pages_used"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_text_x(self):
        bad = json.loads(self.good)
        bad["job"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_string_number(self):
        bad = json.loads(self.good)
        bad["blocks"][1]["page"] = "1"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_bool_number(self):
        bad = json.loads(self.good)
        bad["blocks"][1]["page"] = True
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty(self):
        self.assertTrue(check_grade(self.case, self.good + " x"))
        self.assertTrue(check_grade(self.case, ""))

    def test_char_change(self):
        bad = json.loads(self.good)
        bad["blocks"][3]["text"] = "Oil blades twice a yeas"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_order_changed(self):
        bad = json.loads(self.good)
        bad["blocks"][0], bad["blocks"][1] = bad["blocks"][1], bad["blocks"][0]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_new_page_must_reset_y(self):
        bad = json.loads(self.good)
        bad["blocks"][3]["y_pt"] = 12
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_exact_fit_and_tall_block(self):
        facts = {
            "job_name": "Test Job",
            "page_depth_pt": 100,
            "gap_pt": 0,
            "leading_add_pt": 0,
            "blocks": [
                {"name": "A", "text": "a", "lines": 5, "size_pt": 10, "change": "keep", "delta_pt": 0},
                {"name": "B", "text": "b", "lines": 5, "size_pt": 10, "change": "keep", "delta_pt": 0},
                {"name": "C", "text": "c", "lines": 20, "size_pt": 10, "change": "keep", "delta_pt": 0},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual([b["page"] for b in out["blocks"]], [1, 1, 2])
        self.assertEqual([b["y_pt"] for b in out["blocks"]], [0, 50, 0])


if __name__ == "__main__":
    unittest.main()
