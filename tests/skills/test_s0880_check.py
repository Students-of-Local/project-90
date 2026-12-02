import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0880" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0880_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "intake packet",
    "expected": {
        "full_name": "Dana R. Whitfield",
        "booking_number": "BK-40217",
        "date_of_birth": "1988-03-14",
        "sex": "female",
        "charges": [
            {"statute": "PC 484(a)", "description": "Theft of property", "degree": "misdemeanor"}
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0880(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_name_fails(self):
        bad = json.loads(GOOD)
        bad["full_name"] = "x"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_degree_fails(self):
        bad = json.loads(GOOD)
        bad["charges"][0]["degree"] = "felony"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
