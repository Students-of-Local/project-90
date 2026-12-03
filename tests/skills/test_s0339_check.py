import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0339" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

INPUT = (
    "NETWORK INSTALLATION WORK ORDER\n"
    "Customer: Harbor Supply Co\n"
    "Address block: 10.20.0.0/24\n"
    "10 | Front-Office | user LAN | production | SW-ACC-01 (switch) | 25 hosts\n"
    "99 | Core-Link | WAN link | production | RTR-EDGE-01 (router) | 2 hosts\n"
    "50 | Lab-Bench | user LAN | test bench | WLC-01 (controller) | 10 hosts\n"
    "20 | Servers | user LAN | production | SW-SRV-01 (switch) | 100 hosts\n"
)
FACTS = {
    "site": "Harbor Supply Co",
    "base_network": "10.20.0.0",
    "base_prefix": 24,
    "segments": [
        {"name": "Front-Office", "vlan_id": 10, "kind": "lan_vlan", "role": "production", "device": "SW-ACC-01", "device_type": "switch", "hosts": 25},
        {"name": "Core-Link", "vlan_id": 99, "kind": "wan_link", "role": "production", "device": "RTR-EDGE-01", "device_type": "router", "hosts": 2},
        {"name": "Lab-Bench", "vlan_id": 50, "kind": "lan_vlan", "role": "test_bench", "device": "WLC-01", "device_type": "controller", "hosts": 10},
        {"name": "Servers", "vlan_id": 20, "kind": "lan_vlan", "role": "production", "device": "SW-SRV-01", "device_type": "switch", "hosts": 100},
    ],
}


class TestS0339(unittest.TestCase):
    def setUp(self):
        self.exp = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_worked_example_values(self):
        s = self.exp["segments"]
        self.assertEqual(s[0]["network"], [10, 20, 0, 128])
        self.assertEqual(s[1]["network"], [10, 20, 0, 160])
        self.assertEqual(s[2]["network"], [10, 20, 0, 176])
        self.assertEqual(s[3]["network"], [10, 20, 0, 0])
        self.assertEqual(self.exp["addresses_used"], 180)
        self.assertEqual(self.exp["addresses_free"], 76)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        fenced = "```json\n" + json.dumps(self.exp) + "\n```"
        self.assertEqual(check.check_grade(self.case, fenced), [])

    def test_no_space_and_carry(self):
        facts = {
            "site": "Quillon Depot", "base_network": "172.16.8.0", "base_prefix": 23,
            "segments": [
                {"name": "Small-LAN", "vlan_id": 5, "kind": "lan_vlan", "role": "production", "device": "SW-1", "device_type": "switch", "hosts": 20},
                {"name": "Big-LAN", "vlan_id": 6, "kind": "lan_vlan", "role": "production", "device": "HUB-1", "device_type": "hub", "hosts": 300},
            ],
        }
        exp = answer_mod.answer(facts)
        self.assertEqual(exp["segments"][0]["status"], "no_space")
        self.assertEqual(exp["segments"][1]["interface_mode"], "shared")
        self.assertEqual(exp["addresses_free"], 0)
        text = "Quillon Depot Small-LAN SW-1 Big-LAN HUB-1"
        case = {"input": text, "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])

    def test_bad_outputs_fail(self):
        good = self.exp
        bads = []
        b = copy.deepcopy(good); b["segments"][0]["prefix"] = 26; bads.append(json.dumps(b))
        b = copy.deepcopy(good); del b["addresses_free"]; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["site"] = "x"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["segments"][1]["vlan_id"] = "99"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["segments"][3]["network"] = [10, 20, 0, 1]; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["segments"][0], b["segments"][3] = b["segments"][3], b["segments"][0]; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["segments"][2]["interface_mode"] = "trunk"; bads.append(json.dumps(b))
        bads.append(json.dumps(good) + "x")
        bads.append("")
        bads.append("{}")
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, bad), bad[:60])

    def test_runtime_flags_overlap(self):
        b = copy.deepcopy(self.exp)
        b["segments"][0]["network"] = [10, 20, 0, 0]
        b["segments"][0]["gateway"] = [10, 20, 0, 1]
        b["segments"][0]["broadcast"] = [10, 20, 0, 31]
        self.assertTrue(check.check_runtime(INPUT, json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
