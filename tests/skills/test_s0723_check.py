import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0723" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0723_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "transmission_id": "TX-4471",
    "channel": "Harbor Two",
    "fidelity_status": "above",
    "brightness_status": "within",
    "contrast_status": "below",
    "regulation_outcome": "adjust_required",
}
CASE = {"input": "x", "expected": EXPECTED}
import json


class TestS0723(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, fidelity_status="within")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED, transmission_id=4471)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
