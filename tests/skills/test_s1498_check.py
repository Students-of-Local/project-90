import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1498" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1498_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Vehicle TRL-204 carries Steel coil bundle, weight 18,400 kg, capacity 20,000 kg.",
    "expected": {
        "vehicle_id": "TRL-204",
        "cargo_name": "Steel coil bundle",
        "capacity_ok": True,
        "securing_ok": True,
        "stability_ok": True,
        "transportable": True,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1498Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_transportable_fails(self):
        bad = dict(CASE["expected"], transportable=False)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_boolean_fails(self):
        bad = dict(CASE["expected"], capacity_ok="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_altered_vehicle_id_fails(self):
        bad = dict(CASE["expected"], vehicle_id="TRL-205")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
