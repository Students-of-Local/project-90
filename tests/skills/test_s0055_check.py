import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0055" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0055_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE_INPUT = {"subject_id": "S-07"}
EXPECTED = {
    "subject_id": "S-07",
    "scheduled_visits": [
        {"visit": "Screening", "date": "2024-03-04", "start": "09:00", "end": "10:00", "location": "Clinic A"}
    ],
}
CASE = {"input": CASE_INPUT, "expected": EXPECTED}


def _good() -> str:
    return json.dumps(EXPECTED)


class TestS0055Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + _good() + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_subject_fails(self):
        bad = dict(EXPECTED, subject_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_time_fails(self):
        bad = json.loads(_good())
        bad["scheduled_visits"][0]["start"] = "09:01"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_format_fails(self):
        bad = json.loads(_good())
        bad["scheduled_visits"][0]["date"] = "03/04/2024"
        self.assertTrue(check_runtime(CASE_INPUT, json.dumps(bad)))

    def test_overlap_at_same_location_fails(self):
        bad = json.loads(_good())
        dup = dict(bad["scheduled_visits"][0], visit="Baseline", start="09:30", end="10:30")
        bad["scheduled_visits"].append(dup)
        self.assertTrue(check_runtime(CASE_INPUT, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(_good())
        bad["scheduled_visits"] = {}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
