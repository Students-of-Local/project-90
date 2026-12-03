import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0599" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0599_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {"instrument": "Marlow Fire Policy", "jurisdiction": "State of Varn", "section_label": "Section 14.2(b)", "effective_year": 2011, "coverage_limit": 250000.0, "exclusions": ["flood damage", "intentional acts"], "holding": "applies"}
CASE = {"input": "ignored", "expected": EXPECTED}


class TestS0599Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_limit_fails(self):
        bad = dict(EXPECTED, coverage_limit=250001)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_holding_fails(self):
        bad = dict(EXPECTED, holding="partial")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_year_fails(self):
        bad = dict(EXPECTED, effective_year="2011")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
