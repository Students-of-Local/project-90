import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s1136" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "files": [
        {"file_name": "Harbor Supply Co Flyer.indd", "source_format": "indd", "color_mode": "CMYK", "ppi": 300, "destination": "print"},
        {"file_name": "shop_photo.tif", "source_format": "tiff", "color_mode": "RGB", "ppi": 150, "destination": "print"},
        {"file_name": "banner_hero.psd", "source_format": "psd", "color_mode": "RGB", "ppi": 300, "destination": "web"},
        {"file_name": "logo_mark.ai", "source_format": "ai", "color_mode": "CMYK", "ppi": 72, "destination": "web"},
    ]
}
INPUT = (
    "Intake sheet\n"
    "Harbor Supply Co Flyer.indd | CMYK | 300 ppi | press\n"
    "shop_photo.tif | RGB | 150 ppi | print shop\n"
    "banner_hero.psd | RGB | 300 ppi | online\n"
    "logo_mark.ai | CMYK | 72 ppi | website\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class CheckTest(unittest.TestCase):
    def test_expected_values(self):
        f = EXPECTED["files"]
        self.assertEqual(f[0]["target_format"], "pdf")
        self.assertEqual(f[1]["status"], "low_res")
        self.assertEqual(f[1]["color_step"], "to_cmyk")
        self.assertEqual(f[2]["status"], "resample_down")
        self.assertEqual(f[3]["target_format"], "svg")
        self.assertEqual(f[3]["color_step"], "to_rgb")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_valid_in_fence_passes(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_wrong_status(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][1]["status"] = "ok"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_format(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][2]["target_format"] = "png"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["files"][0]["status"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_x(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][0]["file_name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][0]["resolution_ppi"] = "300"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_case_change_in_name(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][0]["file_name"] = "Harbor Supply Co Flyer.INDD"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_swapped_order(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][0], bad["files"][1] = bad["files"][1], bad["files"][0]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_empty(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_runtime_catches_contradiction(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"][3]["status"] = "low_res"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
