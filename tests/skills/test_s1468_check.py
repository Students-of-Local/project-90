import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1468" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1468_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "driver": "Ilse Varga",
    "vehicle": "Unit TR-2201",
    "log_kind": "hours",
    "entries": [
        {"date": "2026-03-02", "label": "Morning run", "hours": 4.5, "status": "driving"},
        {"date": "2026-03-02", "label": "Loading", "hours": 1.0, "status": "on_duty"},
    ],
    "total_hours": 5.5,
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS1468Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_hours=6.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_driver_fails(self):
        bad = dict(EXPECTED, driver="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_hours_fails(self):
        bad = json.loads(self.good())
        bad["entries"][0]["hours"] = "4.5"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_entry_fails(self):
        bad = json.loads(self.good())
        bad["entries"] = bad["entries"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime_fail := check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
