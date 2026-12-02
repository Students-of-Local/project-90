import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0946" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0946", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "animal_name": "Juniper", "species": "African grey parrot", "date": "2026-02-10",
    "health_status": "healthy", "diet_item": "pelleted mix", "diet_amount_g": 45,
    "behavior_note": "settled well during training.", "behavior_category": "calm",
}
CASE = {"input": "x", "expected": EXPECTED}


class CheckS0946(unittest.TestCase):
    def good(self):
        import json
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, self.good()), [])

    def test_wrong_amount_fails(self):
        import json
        bad = dict(EXPECTED, diet_amount_g="45")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_bad_category_fails(self):
        import json
        bad = dict(EXPECTED, behavior_category="happy")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + self.good() + "\n```"))


if __name__ == "__main__":
    unittest.main()
