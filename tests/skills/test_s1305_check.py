import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1305" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1305_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "client": "Harbor Supply Co",
    "job_name": "Deck Rebuild",
    "materials_subtotal": 404.0,
    "labor_total": 1017.5,
    "markup_amount": 40.4,
    "grand_total": 1461.9,
}
CASE = {"input": "x", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS1305Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["grand_total"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, grand_total="1461.9")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_client_fails(self):
        bad = dict(EXPECTED, client="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_markup_on_labor_fails(self):
        bad = dict(EXPECTED, markup_amount=101.75)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
