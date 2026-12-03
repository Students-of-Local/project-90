import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1418" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1418_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {"malfunctions": [{
    "machine_id": "Line 4 Extruder",
    "date": "2026-03-14",
    "time": "2026-03-14T09:30:00Z",
    "malfunction_type": "spinneret_clog",
    "description": "Spinneret plate partially clogged",
    "action_taken": "cleaned with solvent",
    "downtime_minutes": 45,
}]}


class TestS1418(unittest.TestCase):
    def setUp(self):
        self.case = {"input": "x", "expected": EXPECTED}

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(self.case, json.dumps(EXPECTED)), [])

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["malfunctions"][0]["downtime_minutes"] = "45"
        self.assertTrue(mod.check_grade(self.case, json.dumps(bad)))

    def test_wrong_enum_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["malfunctions"][0]["malfunction_type"] = "jam"
        self.assertTrue(mod.check_grade(self.case, json.dumps(bad)))

    def test_changed_text_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["malfunctions"][0]["machine_id"] = "line 4 extruder"
        self.assertTrue(mod.check_grade(self.case, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
