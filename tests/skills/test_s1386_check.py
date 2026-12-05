import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1386" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1386_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "ignored",
    "expected": {
        "part_no": "BRK-4471",
        "results": [
            {"name": "Bore A", "status": "within"},
            {"name": "Slot width", "status": "out"},
            {"name": "Chamfer", "status": "missing"},
        ],
    },
}


class TestS1386Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({"part_no": "BRK-4471", "results": [
            {"name": "Bore A", "status": "out"},
            {"name": "Slot width", "status": "out"},
            {"name": "Chamfer", "status": "missing"}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_missing_result_fails(self):
        bad = json.dumps({"part_no": "BRK-4471", "results": [
            {"name": "Bore A", "status": "within"}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_non_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
