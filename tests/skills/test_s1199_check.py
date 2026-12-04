import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1199" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1199_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Change of address for Maria Ostrowski effective 14 March 2026.",
    "expected": {
        "form_type": "address_change",
        "customer_name": "Maria Ostrowski",
        "effective_date": "2026-03-14",
        "service_level": "none",
        "tracking_number": "NONE",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1199(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_date_fails(self):
        bad = json.dumps({**CASE["expected"], "effective_date": "2026-03-15"})
        self.assertTrue(check_grade(CASE, bad))

    def test_bad_form_type_fails(self):
        bad = json.dumps({**CASE["expected"], "form_type": "other"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_fenced_output_still_parses(self):
        fenced = "```json\n" + GOOD + "\n```"
        self.assertEqual(check_grade(CASE, fenced), [])

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "notes": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
