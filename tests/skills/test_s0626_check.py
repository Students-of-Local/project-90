from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0626_check", CHECK_PATH)
s0626_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s0626_check)
check_runtime = s0626_check.check_runtime
check_grade = s0626_check.check_grade

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0626" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("s0626_answer", ANSWER_PATH)
s0626_answer = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(s0626_answer)
answer = s0626_answer.answer


class TestS0626Checker(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "course_code": "ARCH-5310",
            "assignment_title": "Comparative Analysis of High-Performance Glazing Systems",
            "materials": [
                {
                    "item_id": "SRC-01",
                    "title": "Aerogel Double-Skin Cavities in Boreal Climates",
                    "material_type": "journal_article",
                    "pages": 22,
                    "topic_match": "yes",
                    "availability": "digital_open",
                },
                {
                    "item_id": "SRC-02",
                    "title": "1920s Bauhaus Steel-Framed Window Assemblies",
                    "material_type": "archival_spec",
                    "pages": 14,
                    "topic_match": "yes",
                    "availability": "interlibrary_loan",
                },
                {
                    "item_id": "SRC-03",
                    "title": "Handbook of Hydraulic Cements and Admixtures",
                    "material_type": "monograph",
                    "pages": 50,
                    "topic_match": "no",
                    "availability": "library_reserve",
                },
            ],
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "course syllabus excerpt...",
            "expected": self.expected,
        }

    def test_valid_exact_match_passes(self):
        out_str = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], out_str), [])
        self.assertEqual(check_grade(self.case, out_str), [])

    def test_float_equivalent_integer_passes(self):
        modified = json.loads(json.dumps(self.expected))
        modified["total_items"] = 3.0
        out_str = json.dumps(modified)
        self.assertEqual(check_grade(self.case, out_str), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_dropped_field_fails(self):
        modified = json.loads(json.dumps(self.expected))
        del modified["course_code"]
        self.assertTrue(check_grade(self.case, json.dumps(modified)))

    def test_first_text_field_set_to_x_fails(self):
        modified = json.loads(json.dumps(self.expected))
        modified["course_code"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(modified)))

    def test_field_changed_type_fails(self):
        modified = json.loads(json.dumps(self.expected))
        modified["total_items"] = "3"
        self.assertTrue(check_grade(self.case, json.dumps(modified)))

    def test_non_integer_float_fails(self):
        modified = json.loads(json.dumps(self.expected))
        modified["total_items"] = 3.4
        self.assertTrue(check_grade(self.case, json.dumps(modified)))

    def test_one_character_changed_fails(self):
        modified = json.loads(json.dumps(self.expected))
        modified["assignment_title"] = modified["assignment_title"][:-1] + "!"
        self.assertTrue(check_grade(self.case, json.dumps(modified)))

    def test_junk_appended_fails(self):
        out_str = json.dumps(self.expected) + "\nextra_garbage"
        self.assertTrue(check_grade(self.case, out_str))


if __name__ == "__main__":
    unittest.main()
