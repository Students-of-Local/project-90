import importlib.util
import json
import unittest
from pathlib import Path

_CHECK = Path(__file__).resolve().parents[2] / "skills" / "s0470" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0470_check", _CHECK)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Board: Harbor Logic Rev C",
    "expected": {
        "board": "Harbor Logic Rev C",
        "layers": [
            {"layer": "Top Copper", "mask_file": "HLR_TOP.gbr", "aperture_count": 12, "flash_count": 1204},
            {"layer": "Bottom Copper", "mask_file": "HLR_BOT.gbr", "aperture_count": 9, "flash_count": 212},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0470Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_board_fails(self):
        bad = json.loads(GOOD)
        bad["board"] = "harbor logic rev c"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["layers"][0]["flash_count"] = "1204"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_off_by_one_flash_fails(self):
        bad = json.loads(GOOD)
        bad["layers"][0]["flash_count"] = 1205
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_layer_fails(self):
        bad = json.loads(GOOD)
        bad["layers"] = bad["layers"][:1]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
