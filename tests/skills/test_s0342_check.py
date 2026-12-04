import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0342" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "ticket": "CHG-4471",
    "items": [
        {"host": "fw-edge-02", "package": "Northgate Edge Firewall", "category": "firewall",
         "host_os": "linux", "installer_platform": "linux", "installed_version": "none", "required_version": "4.10.0"},
        {"host": "Harbor Supply Co Branch PC", "package": "ClearGuard AV", "category": "antivirus",
         "host_os": "windows", "installer_platform": "windows", "installed_version": "4.9.2", "required_version": "4.10.0"},
        {"host": "mon-01", "package": "NetPulse Agent", "category": "monitoring_agent",
         "host_os": "macos", "installer_platform": "windows", "installed_version": "2.0", "required_version": "2.0.0"},
        {"host": "sw-lab-3", "package": "PortScope", "category": "network_utility",
         "host_os": "linux", "installer_platform": "linux", "installed_version": "1.5.0", "required_version": "1.4.9"},
    ],
}
INPUT = ("Change ticket CHG-4471.\n| fw-edge-02 | Northgate Edge Firewall |\n| Harbor Supply Co Branch PC | ClearGuard AV |\n"
         "| mon-01 | NetPulse Agent |\n| sw-lab-3 | PortScope |")


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_answer_values(self):
        acts = [i["action"] for i in self.exp["items"]]
        self.assertEqual(acts, ["install", "upgrade", "blocked", "skip"])
        self.assertEqual(self.exp["changes"], 2)
        self.assertEqual(self.exp["blocked"], 1)

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_bad_fail(self):
        bad = json.loads(self.good)
        bad["items"][1]["action"] = "skip"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["changes"] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["changes"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["items"][0]["stage"] = "general_second"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        del bad["ticket"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        self.assertTrue(check.check_grade(self.case, self.good + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good.replace("PortScope", "PortScopf")))


if __name__ == "__main__":
    unittest.main()
