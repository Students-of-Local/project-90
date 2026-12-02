import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0816" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0816_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "encounter facts",
    "expected": {
        "record_entry": "Fundal height consistent with dates. Fetal movement present.",
        "provider_summary": "Prenatal visit at 28 weeks, stable, routine follow-up.",
        "next_visit_date": "2026-02-25",
    },
}


class S0816CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], next_visit_date="2026-02-26")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "provider_summary"}
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "not json"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
