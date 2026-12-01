import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0898" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0898_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Evidence EV-4471 going to the crime lab. Submitted 2024-03-12.",
    "expected": {
        "evidence_id": "EV-4471",
        "destination": "crime_lab",
        "purpose": "legal_proceeding",
        "submitted_on": "2024-03-12",
    },
}


class TestS0898(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_destination_fails(self):
        bad = json.loads(self.good())
        bad["destination"] = "supervisor"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_id_fails(self):
        bad = json.loads(self.good())
        bad["evidence_id"] = "EV-4472"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
