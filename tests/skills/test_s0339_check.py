import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0339" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0339_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "network_type": "LAN",
    "equipment": ["switch", "router"],
    "purpose": "installation",
    "parameters": [{"name": "VLAN ID", "value": "20"}, {"name": "subnet mask", "value": "255.255.255.0"}],
}
CASE = {"input": "Set up a LAN with a switch and router for installation.", "expected": EXPECTED}


class TestS0339Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "purpose"}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_network_fails(self):
        bad = dict(EXPECTED, network_type="WAN")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_value_type_change_fails(self):
        bad = dict(EXPECTED, parameters=[{"name": "VLAN ID", "value": 20}, {"name": "subnet mask", "value": "255.255.255.0"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
