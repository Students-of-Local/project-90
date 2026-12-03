import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1374" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1374_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


CASE = {
    "input": "ignored",
    "expected": {
        "job_name": "Harbor Supply Catalog",
        "blocks": [
            {"block_id": "TXT-07", "x_pt": 36, "y_pt": 72, "final_size_pt": 12},
            {"block_id": "TXT-08", "x_pt": 300, "y_pt": 72, "final_size_pt": 9},
        ],
    },
}


class S1374CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_size_fails(self):
        bad = json.dumps({
            "job_name": "Harbor Supply Catalog",
            "blocks": [
                {"block_id": "TXT-07", "x_pt": 36, "y_pt": 72, "final_size_pt": 10},
                {"block_id": "TXT-08", "x_pt": 300, "y_pt": 72, "final_size_pt": 9},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({
            "job_name": "Harbor Supply Catalog",
            "blocks": [
                {"block_id": "TXT-07", "x_pt": 36, "y_pt": 72, "final_size_pt": "12"},
                {"block_id": "TXT-08", "x_pt": 300, "y_pt": 72, "final_size_pt": 9},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
