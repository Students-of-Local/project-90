import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0342" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0342_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Host Edge-Rtr-07. Installed Harbor VPN Client 4.2.1. Sentinel Firewall 9.0 failed. One blocking issue.",
    "expected": {
        "host": "Edge-Rtr-07",
        "installs": [
            {"software": "Harbor VPN Client", "category": "network", "version": "4.2.1", "status": "installed"},
            {"software": "Sentinel Firewall", "category": "firewall", "version": "9.0", "status": "failed"},
        ],
        "blocking_issues": 1,
    },
}

GOOD = '{"host": "Edge-Rtr-07", "installs": [{"software": "Harbor VPN Client", "category": "network", "version": "4.2.1", "status": "installed"}, {"software": "Sentinel Firewall", "category": "firewall", "version": "9.0", "status": "failed"}], "blocking_issues": 1}'


class TestS0342Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_count_fails(self):
        bad = GOOD.replace('"blocking_issues": 1', '"blocking_issues": 2')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"failed"', '"installed"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
