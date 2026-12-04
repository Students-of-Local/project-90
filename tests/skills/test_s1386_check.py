import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1386" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1386_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Part PN-4471. Bore A diameter 12.5 mm; Slot width 8.0 mm. Program: Bore A 12.5, Slot width 8.2.",
    "expected": {
        "part_number": "PN-4471",
        "overall": "fail",
        "results": [
            {"feature_name": "Bore A diameter", "status": "match"},
            {"feature_name": "Slot width", "status": "mismatch"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1386Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_runtime_passes_valid(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])

    def test_wrong_overall_fails(self):
        bad = json.dumps(dict(CASE["expected"], overall="pass"))
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        exp = json.loads(GOOD)
        exp["results"][1]["status"] = "match"
        self.assertTrue(check_grade(CASE, json.dumps(exp)))

    def test_dropped_feature_fails(self):
        exp = json.loads(GOOD)
        exp["results"] = exp["results"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(exp)))

    def test_lowercased_part_number_fails(self):
        exp = json.loads(GOOD)
        exp["part_number"] = "pn-4471"
        self.assertTrue(check_grade(CASE, json.dumps(exp)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
