import copy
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

FACTS = {
    "job_name": "Harbor Supply Co Spring Flyer",
    "page_width_pt": 612, "page_height_pt": 792,
    "margin_top_pt": 54, "margin_bottom_pt": 54,
    "margin_left_pt": 54, "margin_right_pt": 54,
    "char_width_pct": 50, "leading_add_pt": 4, "gap_pt": 10, "min_size_pt": 16,
    "blocks": [
        {"text": "Spring Clearance Sale", "chars": 21, "requested_size_pt": 48, "indent_pt": 0, "start": "flow"},
        {"text": "Dock lines, cleats and bumpers", "chars": 30, "requested_size_pt": 24, "indent_pt": 0, "start": "flow"},
        {"text": "Sale ends Sunday at all Harbor Supply Co stores", "chars": 47, "requested_size_pt": 36, "indent_pt": 18, "start": "flow"},
        {"text": "Free delivery on orders over 200 dollars within the harbor district", "chars": 67, "requested_size_pt": 18, "indent_pt": 0, "start": "flow"},
        {"text": "Open daily 8 to 6", "chars": 17, "requested_size_pt": 30, "indent_pt": 0, "start": "new_page"},
    ],
}


def make_input(facts):
    lines = ["JOB TICKET - " + facts["job_name"]]
    for b in facts["blocks"]:
        lines.append(b["text"])
    return "\n".join(lines)


class S1374Test(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.exp}

    def test_worked_example_values(self):
        e = self.exp
        self.assertEqual(e["page_count"], 2)
        self.assertEqual(e["text_width_pt"], 504)
        self.assertEqual([b["size_pt"] for b in e["blocks"]], [48, 24, 21, 16, 30])
        self.assertEqual([b["y_pt"] for b in e["blocks"]], [54, 116, 154, 189, 54])
        self.assertEqual(e["blocks"][3]["lines"], 2)
        self.assertEqual(e["blocks"][3]["fit"], "set_to_minimum")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_runtime(self.case["input"], json.dumps(self.exp)), [])

    def test_overflow_moves_to_next_page(self):
        facts = copy.deepcopy(FACTS)
        facts["page_height_pt"] = 300
        facts["blocks"][4]["start"] = "flow"
        e = ans.answer(facts)
        self.assertGreaterEqual(e["page_count"], 2)
        case = {"input": make_input(facts), "expected": e}
        self.assertEqual(check.check_grade(case, json.dumps(e)), [])

    def _bad(self, mutate):
        o = copy.deepcopy(self.exp)
        mutate(o)
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_bad_outputs(self):
        self._bad(lambda o: o.pop("page_count"))
        self._bad(lambda o: o.update(job_name="x"))
        self._bad(lambda o: o.update(page_count="2"))
        self._bad(lambda o: o.update(page_count=True))
        self._bad(lambda o: o["blocks"][0].update(size_pt=47))
        self._bad(lambda o: o["blocks"][2].update(x_pt=54))
        self._bad(lambda o: o["blocks"][1].update(y_pt=117))
        self._bad(lambda o: o["blocks"][3].update(fit="reduced"))
        self._bad(lambda o: o["blocks"][3].update(lines=1))
        self._bad(lambda o: o["blocks"][0].update(text="Spring Clearance Sal"))
        self._bad(lambda o: o["blocks"][0].update(text="x"))
        self._bad(lambda o: o["blocks"].pop())
        self._bad(lambda o: o["blocks"][4].update(page=1))

    def test_text_outputs(self):
        good = json.dumps(self.exp)
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, good + " junk"))
        self.assertTrue(check.check_grade(self.case, "```json\n" + good + "\n```"))
        self.assertTrue(check.check_grade(self.case, good[:-1] + "x"))

    def test_whole_float_ok(self):
        o = copy.deepcopy(self.exp)
        o["blocks"][0]["size_pt"] = 48.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])


if __name__ == "__main__":
    unittest.main()
