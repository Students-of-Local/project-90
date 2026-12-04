import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1136" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "job_name": "Harbor Supply Co spring flyer",
    "destination": "print",
    "files": [
        {"file_name": "cover_art", "source_format": "psd", "color_mode": "rgb", "resolution_ppi": 240},
        {"file_name": "flyer_layout", "source_format": "indd", "color_mode": "cmyk", "resolution_ppi": 300},
        {"file_name": "logo", "source_format": "svg", "color_mode": "rgb", "resolution_ppi": 72},
    ],
}
INPUT = (
    "JOB TICKET 4471 - Harbor Supply Co spring flyer\n"
    "Output: for print (press-ready)\n"
    "cover_art | Photoshop | RGB | 240 ppi\n"
    "flyer_layout | InDesign | CMYK | 300 ppi\n"
    "logo | SVG | RGB | 72 ppi\n"
)


class TestS1136(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertEqual(self.expected["job_status"], "hold_for_new_art")
        self.assertEqual(self.expected["files"][0]["target_format"], "tiff")
        self.assertEqual(self.expected["files"][0]["resolution_action"], "flag_low_res")
        self.assertEqual(self.expected["files"][2]["color_action"], "convert_to_cmyk")

    def test_web_boundaries(self):
        f = {
            "job_name": "Quillon Depot web update",
            "destination": "web",
            "files": [
                {"file_name": "badge", "source_format": "png", "color_mode": "rgb", "resolution_ppi": 72},
                {"file_name": "photo", "source_format": "tif", "color_mode": "cmyk", "resolution_ppi": 300},
            ],
        }
        a = answer_mod.answer(f)
        self.assertEqual(a["files"][0]["resolution_action"], "ok")
        self.assertEqual(a["files"][1]["target_format"], "jpg")
        self.assertEqual(a["files"][1]["color_action"], "convert_to_rgb")
        self.assertEqual(a["job_status"], "ready")

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["files"][0]["color_action"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][1]["resolution_action"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["target_format"] = "pdf_x1a"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["job_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"] = "none"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["job_status"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["file_name"] = "cover_arT"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reorder_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_inconsistent_status(self):
        bad = copy.deepcopy(self.expected)
        bad["job_status"] = "ready"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
