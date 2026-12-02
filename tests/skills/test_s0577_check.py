import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0577_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Customer Harbor Supply Co requests streamflow for ST-4421.",
    "expected": {
        "customer": "Harbor Supply Co",
        "station": "ST-4421",
        "request_type": "streamflow",
        "record_count": 2,
        "mean_value": 12.88,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0577(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_customer_fails(self):
        bad = json.dumps({**CASE["expected"], "customer": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_count_type_fails(self):
        bad = json.dumps({**CASE["expected"], "record_count": "2"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "junk"})
        self.assertTrue(check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
