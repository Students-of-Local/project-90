import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0427" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0427", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Robot Cell Beta 7 backs up PICK_TRAY.PRG (program, v3.0, checksum ok) to /srv/bk/beta7.",
    "expected": {
        "robot_name": "Cell Beta 7",
        "records": [{"item_name": "PICK_TRAY.PRG", "kind": "program", "destination": "/srv/bk/beta7", "complete": "yes"}],
    },
}


class TestS0427(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_complete_fails(self):
        bad = json.loads(self.good())
        bad["records"][0]["complete"] = "no"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_code_fence_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
