import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0839" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0839_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "site Left Breast; prescribed 5000 cGy; organ Left Lung limit 2000 cGy; surface regular; wedge 30 degrees.",
    "expected": {
        "treatment_site": "Left Breast",
        "devices": ["wedge_filter", "shield"],
        "shielding_required": "yes",
        "organ_at_risk": "Left Lung",
    },
}


class TestS0839Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_devices_fails(self):
        bad = json.dumps({**CASE["expected"], "devices": ["compensator"]})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_shielding_fails(self):
        bad = json.dumps({**CASE["expected"], "shielding_required": "no"})
        self.assertTrue(check_grade(CASE, bad))

    def test_changed_site_fails(self):
        bad = json.dumps({**CASE["expected"], "treatment_site": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
