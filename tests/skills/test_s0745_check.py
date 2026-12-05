import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0745" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "files": [
        {"name": "Harbor Supply Co logo v3.psd", "kind": "work_product", "project_status": "delivered", "age_months": 30, "size_mb": 48.2, "license": "owned", "duplicate": "no"},
        {"name": "Dock sunrise 0412.jpg", "kind": "photo", "project_status": "active", "age_months": 3, "size_mb": 6.5, "license": "licensed_active", "duplicate": "no"},
        {"name": "Dock sunrise 0412 copy.jpg", "kind": "photo", "project_status": "active", "age_months": 3, "size_mb": 6.5, "license": "licensed_active", "duplicate": "yes"},
        {"name": "Fern pattern.ai", "kind": "image", "project_status": "abandoned", "age_months": 8, "size_mb": 12.0, "license": "owned", "duplicate": "no"},
        {"name": "Menu board.png", "kind": "image", "project_status": "abandoned", "age_months": 20, "size_mb": 1240.5, "license": "owned", "duplicate": "no"},
        {"name": "Cafe stock 88.jpg", "kind": "photo", "project_status": "delivered", "age_months": 40, "size_mb": 9.1, "license": "licensed_expired", "duplicate": "no"},
    ]
}

INPUT = (
    "Northgate Design Studio - asset inventory\n"
    "1 | Harbor Supply Co logo v3.psd | Work product | Delivered | 30 months old | 48.2 MB | Owned | unique\n"
    "2 | Dock sunrise 0412.jpg | Photo | Active project | 3 months old | 6.5 MB | License active | unique\n"
    "3 | Dock sunrise 0412 copy.jpg | Photo | Active project | 3 months old | 6.5 MB | License active | duplicate of row 2\n"
    "4 | Fern pattern.ai | Image | Cancelled | 8 months old | 12.0 MB | Owned | unique\n"
    "5 | Menu board.png | Image | Cancelled | 20 months old | 1,240.5 MB | Owned | unique\n"
    "6 | Cafe stock 88.jpg | Photo | Delivered | 40 months old | 9.1 MB | License expired | unique\n"
)


class TestS0745(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        decs = [f["decision"] for f in self.expected["files"]]
        self.assertEqual(decs, ["archive", "keep_active", "delete_duplicate", "review", "archive", "remove_license_expired"])
        self.assertEqual(self.expected["archive_count"], 2)
        self.assertAlmostEqual(self.expected["archive_total_mb"], 1288.7)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " ok"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["archive_total_mb"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][3]["decision"] = "archive"
        bad["files"][3]["folder"] = "images"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_folder_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0]["folder"] = "images"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["archive_total_mb"] = 1288.6
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["archive_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["archive_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][0], bad["files"][1] = bad["files"][1], bad["files"][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_name_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][1]["name"] = "Dock sunrise 0413.jpg"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_flags_folder_mismatch(self):
        bad = copy.deepcopy(self.expected)
        bad["files"][1]["folder"] = "photos"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_boundary_twelve_months(self):
        facts = {"files": [dict(FACTS["files"][3], age_months=12)]}
        res = answer_mod.answer(facts)
        self.assertEqual(res["files"][0]["decision"], "archive")
        self.assertEqual(res["files"][0]["folder"], "images")


if __name__ == "__main__":
    unittest.main()
