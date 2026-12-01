import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0059" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0059_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Area Northwood Reservoir. Quality reading 8.1, threshold 7.0. Reported on 2026-05-02.",
    "expected": {
        "area": "Northwood Reservoir",
        "measure": "quality",
        "reading": 8.1,
        "status": "above_threshold",
        "report_date": "2026-05-02",
    },
}

GOOD = '{"area": "Northwood Reservoir", "measure": "quality", "reading": 8.1, "status": "above_threshold", "report_date": "2026-05-02"}'


class TestS0059(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fences_fail(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_status_fails(self):
        bad = GOOD.replace("above_threshold", "within_threshold")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("8.1", "\"8.1\"")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ", \"note\": \"x\"}"
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
