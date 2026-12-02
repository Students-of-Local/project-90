import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1134" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1134_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Project: Harbor Supply Co catalog. FB-1: Modify the cover logo spacing, pending. FB-2: Page 4 approved as is, applied.",
    "expected": {
        "project": "Harbor Supply Co catalog",
        "items": [
            {"item_id": "FB-1", "revision_needed": "yes", "status": "open"},
            {"item_id": "FB-2", "revision_needed": "no", "status": "done"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S1134CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({
            "project": "Harbor Supply Co catalog",
            "items": [
                {"item_id": "FB-1", "revision_needed": "yes", "status": "done"},
                {"item_id": "FB-2", "revision_needed": "no", "status": "done"},
            ],
        })
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_dropped_item_fails(self):
        bad = json.dumps({"project": "Harbor Supply Co catalog", "items": [CASE["expected"]["items"][0]]})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
