import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0865" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0865_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Facility: Harbor Lab Annex. Counted 9, logged 14.",
    "expected": {
        "facility": "Harbor Lab Annex",
        "report_date": "2026-03-14",
        "animals_recorded": 12,
        "animals_fed": 11,
        "supply_item": "Bedding Chips",
        "units_on_hand": 9,
        "units_reordered": 5,
        "reconciled": "short",
    },
}


def good() -> str:
    return json.dumps(CASE["expected"])


class TestS0865(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, good()), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], reconciled="matches")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], animals_fed="11")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + good() + "\n```"))


if __name__ == "__main__":
    unittest.main()
