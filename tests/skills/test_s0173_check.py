import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0173" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0173_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Subject: Harbor Supply Co.",
    "expected": {
        "subject": "Harbor Supply Co",
        "gathered": [
            {"doc_id": "INV-101", "doc_type": "invoice", "included": "yes"},
            {"doc_id": "BS-77", "doc_type": "bank statement", "included": "no"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0173(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_included_fails(self):
        bad = json.dumps({
            "subject": "Harbor Supply Co",
            "gathered": [
                {"doc_id": "INV-101", "doc_type": "invoice", "included": "no"},
                {"doc_id": "BS-77", "doc_type": "bank statement", "included": "no"},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_dropped_document_fails(self):
        bad = json.dumps({
            "subject": "Harbor Supply Co",
            "gathered": [{"doc_id": "INV-101", "doc_type": "invoice", "included": "yes"}],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_bad_subject_case_fails(self):
        bad = json.dumps({"subject": "harbor supply co", "gathered": CASE["expected"]["gathered"]})
        self.assertTrue(check_grade(CASE, bad))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
