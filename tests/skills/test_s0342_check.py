import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0342" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0342_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "package_name": "Sentinel Shield",
    "package_version": "4.2.1",
    "firewall_policy": "default_deny",
    "allowed_ports": 3,
    "install_window": "maintenance",
    "hosts": [
        {"host_name": "edge-01", "install_status": "installed"},
        {"host_name": "edge-02", "install_status": "pending"},
    ],
}
CASE = {"input": "request text", "expected": EXPECTED}


class S0342CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_policy_fails(self):
        bad = dict(EXPECTED, firewall_policy="none")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_port_fails(self):
        bad = dict(EXPECTED, allowed_ports="3")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, hosts=[{"host_name": "edge-01", "install_status": "failed"}, EXPECTED["hosts"][1]])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(mod.check_runtime("x", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
