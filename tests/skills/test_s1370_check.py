import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1370" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1370_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "work_order": "WO-40817",
    "part_name": "Harbor Lift Bracket",
    "amperage_a": 132.0,
    "voltage_v": 19.0,
    "travel_mm_per_min": 252.0,
    "gas_flow_lpm": 9.0,
}
CASE = {"input": "x", "expected": EXPECTED}


def good():
    return json.dumps(EXPECTED)


class TestS1370Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])

    def test_fences_fail(self):
        self.assertTrue(check_grade(CASE, "```json\n" + good() + "\n```"))

    def test_number_as_string_fails(self):
        bad = dict(EXPECTED, amperage_a="132.0")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(EXPECTED, voltage_v=19.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_case_changed_fails(self):
        bad = dict(EXPECTED, part_name="harbor lift bracket")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_field_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
