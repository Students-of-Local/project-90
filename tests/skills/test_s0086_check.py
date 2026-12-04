import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0086" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0086_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Property: Harbor Inn",
    "expected": {
        "property": "Harbor Inn",
        "total_collected": 200.5,
        "total_expenditures": 45.25,
        "net_funds": 155.25,
    },
}

GOOD = '{"property": "Harbor Inn", "total_collected": 200.5, "total_expenditures": 45.25, "net_funds": 155.25}'


class TestS0086Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_net_fails(self):
        bad = GOOD.replace("155.25", "155.26")
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("200.5", "\"200.5\"")
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_property_fails(self):
        bad = GOOD.replace("Harbor Inn", "harbor inn")
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
