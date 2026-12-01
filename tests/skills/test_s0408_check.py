import importlib.util
import json
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "skills" / "s0408" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {"input": {}, "expected": {"assignments": [{"worker": "Ana", "machine": "M1", "hours": 4.0}]}}


class T(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_worker_fails(self):
        bad = json.dumps({"assignments": [{"worker": "x", "machine": "M1", "hours": 4.0}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_hours_fails(self):
        bad = json.dumps({"assignments": [{"worker": "Ana", "machine": "M1", "hours": 5.0}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
