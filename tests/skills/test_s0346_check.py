import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0346" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0346_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Installed new edge switch EdgeSw-4 at Harbor Lab on 2024-05-02, owner Tomas Reyes.",
    "expected": {
        "change_type": "installation",
        "site": "Harbor Lab",
        "device": "EdgeSw-4",
        "date": "2024-05-02",
        "owner": "Tomas Reyes",
        "summary": "Installed new edge switch EdgeSw-4.",
        "steps": ["rack it", "connect uplink"],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0346Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_change_type_fails(self):
        bad = dict(CASE["expected"], change_type="removal")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = dict(CASE["expected"], device="EdgeSw-5")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(CASE["expected"], steps="rack it")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], notes="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
