import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0596" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0596_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Order an abstract of title and a tax search for Lot 14, Block 3, Alder Ridge Subdivision. Parties: Harbor Supply Co and Marisol Ved.",
    "expected": {
        "evidence_types": ["abstract_of_title", "tax_search"],
        "properties": [{"description": "Lot 14, Block 3, Alder Ridge Subdivision"}],
        "parties": [{"name": "Harbor Supply Co"}, {"name": "Marisol Ved"}],
    },
}


class TestS0596Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, good), [])

    def test_wrong_party_fails(self):
        bad = dict(CASE["expected"])
        bad["parties"] = [{"name": "Harbor Supply"}, {"name": "Marisol Ved"}]
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_missing_evidence_fails(self):
        bad = dict(CASE["expected"])
        bad["evidence_types"] = ["abstract_of_title"]
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"])
        bad["notes"] = "x"
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
