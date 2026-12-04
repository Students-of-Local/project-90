import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0339" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site_name": "Harbor Supply Co",
    "first_mgmt_host": 21,
    "devices": [
        {"hostname": "rtr-edge-01", "device_type": "router", "segment": "wan", "work": "install", "ports": 4, "uplink_ports": 1},
        {"hostname": "SW-ACC-02", "device_type": "switch", "segment": "lan", "work": "test", "ports": 26, "uplink_ports": 2},
        {"hostname": "HUB-03", "device_type": "hub", "segment": "lan", "work": "install", "ports": 8, "uplink_ports": 0},
        {"hostname": "mux-04", "device_type": "multiplexer", "segment": "wan", "work": "test", "ports": 16, "uplink_ports": 2},
    ],
}
INPUT = (
    "WORK ORDER 5521 - Harbor Supply Co\nstart at 10.20.5.21\n"
    "rtr-edge-01 | edge router | WAN | Install | 4 | 1\n"
    "SW-ACC-02 | access switch | LAN | Test | 26 | 2\n"
    "HUB-03 | repeater hub | LAN | Install | 8 | 0\n"
    "mux-04 | multiplexer | WAN | Test | 16 | 2\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual([d["mgmt_host"] for d in EXPECTED["devices"]], [21, 22, 0, 23])
        self.assertEqual(EXPECTED["total_access_ports"], 49)
        self.assertEqual(EXPECTED["managed_devices"], 3)
        self.assertEqual(EXPECTED["devices"][3]["check"], "loopback_test")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_whole_float_ok(self):
        o = copy.deepcopy(EXPECTED)
        o["total_access_ports"] = 49.0
        self.assertEqual(check.check_grade(CASE, json.dumps(o)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " x"))

    def test_dropped_field(self):
        o = copy.deepcopy(EXPECTED)
        del o["managed_devices"]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        del o["devices"][0]["profile"]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_first_text_x(self):
        o = copy.deepcopy(EXPECTED)
        o["site_name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_type_change(self):
        o = copy.deepcopy(EXPECTED)
        o["total_access_ports"] = "49"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["devices"][0]["mgmt_host"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_one_char_hostname(self):
        o = copy.deepcopy(EXPECTED)
        o["devices"][1]["hostname"] = "SW-ACC-03"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_hub_consumes_number(self):
        o = copy.deepcopy(EXPECTED)
        o["devices"][3]["mgmt_host"] = 24
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))

    def test_wrong_profile_for_switch_on_wan(self):
        o = copy.deepcopy(EXPECTED)
        o["devices"][1]["profile"] = "wan_edge"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_wrong_check(self):
        o = copy.deepcopy(EXPECTED)
        o["devices"][1]["check"] = "apply_config"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_wrong_total_runtime_fix(self):
        o = copy.deepcopy(EXPECTED)
        o["total_access_ports"] = 50
        fixes = check.check_runtime(INPUT, json.dumps(o))
        self.assertTrue(any("total_access_ports" in f for f in fixes))

    def test_order_swapped(self):
        o = copy.deepcopy(EXPECTED)
        o["devices"][0], o["devices"][1] = o["devices"][1], o["devices"][0]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
