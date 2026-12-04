import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1374" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1374_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Page 4: Harbor Supply Co notice 10 pt +2.5 top; Quillon Depot schedule 9 pt -1 bottom",
    "expected": {
        "page": "Page 4",
        "blocks": [
            {"block": "Harbor Supply Co notice", "final_size_pt": 12.5, "position": "top"},
            {"block": "Quillon Depot schedule", "final_size_pt": 8, "position": "bottom"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1374Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_size_fails(self):
        bad = json.loads(GOOD)
        bad["blocks"][0]["final_size_pt"] = 12.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["blocks"][1]["final_size_pt"] = "8"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_position_fails(self):
        bad = json.loads(GOOD)
        bad["blocks"][0]["position"] = "middle"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_lowercased_name_fails(self):
        bad = json.loads(GOOD)
        bad["blocks"][0]["block"] = "harbor supply co notice"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
