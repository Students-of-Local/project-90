import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1309" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1309_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Log entry: Chiller Unit CH-4 was replaced on 2026-02-11 by Dana Whitfield. Overhaul document signed off.",
    "expected": {
        "equipment": "Chiller Unit CH-4",
        "work_performed": "replaced",
        "work_date": "2026-02-11",
        "signed_by": "Dana Whitfield",
        "sign_off_status": "signed",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1309Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_work_performed_fails(self):
        bad = dict(CASE["expected"], work_performed="repaired")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(CASE["expected"], work_date="2026-02-12")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_sign_off_fails(self):
        bad = dict(CASE["expected"], sign_off_status="unsigned")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
