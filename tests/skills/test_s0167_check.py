import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "shipment_ref": "SHP-40211",
    "currency": "USD",
    "lines": [
        {"line_no": 1, "base_duty": 1980.0, "additional_duty": 3000.0, "line_total": 4980.0},
        {"line_no": 2, "base_duty": 144.0, "additional_duty": 0.0, "line_total": 144.0},
    ],
    "total_duty": 5124.0,
}
CASE = {"input": "stub", "expected": EXPECTED}


class TestS0167Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_duty=5000.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_percent_as_fraction_fails(self):
        bad = json.loads(self.good())
        bad["lines"][1]["base_duty"] = 0.032
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(self.good())
        bad["total_duty"] = "5124"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_line_fails(self):
        bad = json.loads(self.good())
        bad["lines"] = bad["lines"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime("stub", ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime("stub", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
