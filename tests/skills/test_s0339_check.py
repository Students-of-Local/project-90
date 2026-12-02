import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0339" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "site": "Harbor Supply Co",
    "purpose": "installation",
    "segments": [
        {"segment_name": "Front Office", "device_type": "switch", "link_scope": "LAN", "hosts_required": 20, "vlan_id": 10},
        {"segment_name": "Warehouse Floor", "device_type": "switch", "link_scope": "LAN", "hosts_required": 45, "vlan_id": 20},
        {"segment_name": "Branch Link", "device_type": "router", "link_scope": "WAN", "hosts_required": 2, "vlan_id": 30},
    ],
}
INPUT = (
    "NETWORK WORK ORDER WO-4471\nCustomer: Harbor Supply Co\nJob type: new installation of equipment\n"
    "Segment | Equipment | Scope | Hosts needed | VLAN\n"
    "Front Office | switch | LAN | 20 | 10\n"
    "Warehouse Floor | switch | LAN | 45 | 20\n"
    "Branch Link | router | WAN | 2 | 30\n"
)


class TestS0339(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        s = self.expected["segments"]
        self.assertEqual((s[0]["prefix_length"], s[0]["usable_hosts"], s[0]["spare_hosts"]), (27, 30, 10))
        self.assertEqual((s[1]["prefix_length"], s[1]["subnet_mask_last_octet"]), (26, 192))
        self.assertEqual(s[2]["step"], "set_interface_ip_and_routes")

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_drop_field(self):
        d = json.loads(self.good)
        del d["purpose"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        del d["segments"][0]["step"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_text_x(self):
        d = json.loads(self.good)
        d["site"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type(self):
        d = json.loads(self.good)
        d["segments"][0]["usable_hosts"] = "30"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["segments"][0]["vlan_id"] = 10.0
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_value(self):
        d = json.loads(self.good)
        d["segments"][1]["prefix_length"] = 27
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["segments"][2]["vlan_id"] = 31
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_step_and_purpose(self):
        d = json.loads(self.good)
        d["segments"][0]["step"] = "check_port_link_and_vlan"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["purpose"] = "testing"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_testing_job(self):
        facts = {
            "site": "Pine Ridge Clinic", "purpose": "testing",
            "segments": [
                {"segment_name": "Dock Cameras", "device_type": "controller", "link_scope": "LAN", "hosts_required": 130, "vlan_id": 40},
                {"segment_name": "Phone Trunk", "device_type": "multiplexer", "link_scope": "WAN", "hosts_required": 5, "vlan_id": 50},
            ],
        }
        text = "Site: Pine Ridge Clinic - acceptance testing\nDock Cameras | controller | LAN | 130 | 40\nPhone Trunk | MUX | WAN | 5 | 50\n"
        exp = answer_mod.answer(facts)
        self.assertEqual(exp["segments"][0]["subnet_mask_last_octet"], 0)
        self.assertEqual(exp["segments"][0]["spare_hosts"], 124)
        case = {"input": text, "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        bad = json.loads(json.dumps(exp))
        bad["segments"][0]["subnet_mask_last_octet"] = 255
        self.assertTrue(check.check_grade(case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
