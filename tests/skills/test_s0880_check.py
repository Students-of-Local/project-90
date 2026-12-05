import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0880" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0880_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

ANS = {
    "booking_number": "BK-0042193",
    "prisoner_name": "Ruiz, Alma Delphine",
    "date_of_birth": "1989-03-14",
    "facility": "Harbor Point Jail",
    "charges": [
        {"statute": "PC 459", "description": "burglary, second degree", "severity": "felony", "status": "arraigned"},
        {"statute": "PC 484", "description": "petty theft", "severity": "misdemeanor", "status": "pending"},
    ],
    "charge_count": 2,
}
CASE = {"input": "register excerpt", "expected": ANS}


class S0880CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(ANS)), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + json.dumps(ANS) + "\n```"))

    def test_wrong_date_format_fails(self):
        bad = dict(ANS, date_of_birth="03/14/1989")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_dropped_charge_fails(self):
        bad = dict(ANS, charges=ANS["charges"][:1], charge_count=1)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_type_fails(self):
        bad = dict(ANS, charge_count="2")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_changed_status_fails(self):
        bad = json.loads(json.dumps(ANS))
        bad["charges"][0]["status"] = "pending"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
