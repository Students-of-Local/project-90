import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1136" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "job_number": "JT-20418",
    "files": [
        {"name": "Harbor Supply Co Flyer", "source_format": "indd", "content_type": "page_layout", "source_color": "cmyk", "destination": "print"},
        {"name": "Dock Crew", "source_format": "jpg", "content_type": "photo", "source_color": "rgb", "destination": "web"},
        {"name": "Harbor Logo", "source_format": "eps", "content_type": "vector_logo", "source_color": "cmyk", "destination": "print"},
        {"name": "Team Photo", "source_format": "tif", "content_type": "photo", "source_color": "rgb", "destination": "print"},
    ],
}

INPUT = "\n".join([
    "PREPRESS TICKET JT-20418",
    "1. Harbor Supply Co Flyer.indd - InDesign page layout, CMYK, for print (offset press)",
    "2. Dock Crew.jpg - photo, RGB, for web",
    "3. Harbor Logo.eps - vector logo, CMYK, for print",
    "4. Team Photo.tif - photo, RGB, for print",
])


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["conversions_needed"], 2)
        self.assertEqual([f["action"] for f in e["files"]], ["convert", "keep", "keep", "convert"])
        self.assertEqual(e["files"][3]["tool"], "photoshop")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["conversions_needed"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["job_number"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["conversions_needed"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["conversions_needed"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_float_whole_ok_fraction_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["conversions_needed"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(bad)), [])
        bad["conversions_needed"] = 2.4
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["name"] = "Harbor Supply Co Flyes"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_keep_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][3]["action"] = "keep"
        bad["files"][3]["tool"] = "none"
        bad["conversions_needed"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_tool_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["tool"] = "word"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_count_runtime_fix(self):
        bad = copy.deepcopy(self.expected)
        bad["conversions_needed"] = 3
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any(x.startswith("FIX:") for x in fixes))

    def test_inconsistent_settings_runtime_fix(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["color_mode"] = "rgb"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_second_example(self):
        facts = {
            "job_number": "JT-7731",
            "files": [
                {"name": "Menu Board", "source_format": "psd", "content_type": "raster_graphic", "source_color": "rgb", "destination": "web"},
                {"name": "Riverside Logo", "source_format": "svg", "content_type": "vector_logo", "source_color": "rgb", "destination": "web"},
                {"name": "Annual Report", "source_format": "docx", "content_type": "page_layout", "source_color": "grayscale", "destination": "print"},
            ],
        }
        text = "Intake sheet - ticket JT-7731\nMenu Board.psd\nRiverside Logo.svg\nAnnual Report.docx"
        exp = ans.answer(facts)
        self.assertEqual(exp["conversions_needed"], 2)
        self.assertEqual(check.check_grade({"input": text, "expected": exp}, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
