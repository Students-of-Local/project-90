import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0427" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0427_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "controller Arm-Cell 4 KX ...",
    "expected": {
        "controller": "Arm-Cell 4 KX",
        "backups": [
            {"item_name": "Weld Seam Path", "item_kind": "program", "backup_file": "weld_seam_v214.bak", "source_version": "v2.14", "size_bytes": 48213, "status": "complete"},
            {"item_name": "Gripper Calibration", "item_kind": "parameter_set", "backup_file": "grip_cal_v103.bak", "source_version": "v1.03", "size_bytes": 2210, "status": "incomplete"},
        ],
        "total_bytes": 50423,
        "complete_count": 1,
    },
}

GOOD = json.dumps({
    "controller": "Arm-Cell 4 KX",
    "backups": CASE["expected"]["backups"],
    "total_bytes": 50423,
    "complete_count": 1,
})


class TestS0427(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_bytes"] = 50424
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["total_bytes"] = "50423"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["backups"][1]["status"] = "complete"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
