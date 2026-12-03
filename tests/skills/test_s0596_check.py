import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0596" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0596_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Search Lot 14, Block 3, Mapleridge Addition. Grantor: Harbor Supply Co. Grantee: Dana Okafor. Abstract of title and tax certificate.",
    "expected": {
        "evidence_types": ["abstract_of_title", "tax_certificate"],
        "property_description": "Lot 14, Block 3, Mapleridge Addition",
        "parties": [{"name": "Harbor Supply Co", "role": "grantor"}, {"name": "Dana Okafor", "role": "grantee"}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0596(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_evidence_fails(self):
        bad = json.dumps({**CASE["expected"], "evidence_types": ["survey"]})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_lowercased_name_fails(self):
        bad = json.dumps({**CASE["expected"], "parties": [{"name": "harbor supply co", "role": "grantor"}, {"name": "Dana Okafor", "role": "grantee"}]})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
