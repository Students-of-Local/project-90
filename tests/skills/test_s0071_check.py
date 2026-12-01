import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0071" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0071_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Site: Harbor Point. Corrective repair of gearbox bearing: 8200. Scheduled preventive maintenance on blades: 3100.",
    "expected": {
        "site": "Harbor Point",
        "total_cost": 11300.0,
        "breakdown": [
            {"category": "repair", "cost": 8200.0},
            {"category": "preventive_maintenance", "cost": 3100.0},
        ],
    },
}

GOOD = '{"site": "Harbor Point", "total_cost": 11300, "breakdown": [{"category": "repair", "cost": 8200}, {"category": "preventive_maintenance", "cost": 3100}]}'


class TestS0071Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        bad = "```json\n" + GOOD + "\n```"
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_total_fails(self):
        bad = GOOD.replace("11300", "11301")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("11300", '"11300"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_swapped_category_fails(self):
        bad = GOOD.replace('"repair", "cost": 8200', '"preventive_maintenance", "cost": 8200')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ', "note": "x"}'
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
