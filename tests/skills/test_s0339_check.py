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


CHECK = _load("check")
ANSWER = _load("answer")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

FACTS = {
    "site": "Harbor Street Clinic",
    "supernet": "10.40.7.0/24",
    "vlans": [
        {"vlan_id": 30, "name": "Printers", "devices": 3, "growth_percent": 0},
        {"vlan_id": 10, "name": "Office", "devices": 20, "growth_percent": 25},
        {"vlan_id": 20, "name": "Voice", "devices": 8, "growth_percent": 50},
        {"vlan_id": 99, "name": "Management", "devices": 1, "growth_percent": 0},
    ],
}
INPUT = (
    "LAN INSTALLATION WORK ORDER WO-5521\nSite: Harbor Street Clinic\n"
    "Supernet assigned: 10.40.7.0/24\n"
    "VLAN | Name | Wired devices | Growth allowance\n"
    "30 | Printers | 3 | 0%\n10 | Office | 20 | 25%\n20 | Voice | 8 | 50%\n99 | Management | 1 | 0%\n"
)


class S0339Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        rows = self.expected["vlans"]
        self.assertEqual(rows[0]["network_last_octet"], 48)
        self.assertEqual(rows[1]["network_last_octet"], 0)
        self.assertEqual(rows[1]["required_addresses"], 26)
        self.assertEqual(rows[2]["broadcast_last_octet"], 47)
        self.assertEqual(rows[3]["subnet_mask"], "255.255.255.252")
        self.assertEqual(self.expected["addresses_allocated"], 60)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_decimal_growth(self):
        facts = {"site": "Mill Lane Depot", "supernet": "172.16.12.0/24", "vlans": [
            {"vlan_id": 110, "name": "Warehouse", "devices": 12, "growth_percent": 12.5},
            {"vlan_id": 120, "name": "Cameras", "devices": 16, "growth_percent": 0}]}
        exp = ANSWER.answer(facts)
        self.assertEqual(exp["vlans"][0]["required_addresses"], 15)
        self.assertEqual(exp["vlans"][1]["required_addresses"], 17)
        case = {"input": "Warehouse Cameras", "expected": exp}
        self.assertEqual(check_grade(case, json.dumps(exp)), [])

    def test_drop_field(self):
        bad = json.loads(self.good)
        del bad["vlans"][0]["subnet_mask"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        del bad["addresses_allocated"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_name_x(self):
        bad = json.loads(self.good)
        bad["vlans"][0]["name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = json.loads(self.good)
        bad["vlans"][1]["prefix_length"] = "27"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["addresses_allocated"] = True
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = json.loads(self.good)
        bad["vlans"][2]["required_addresses"] = 14
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = self.good.replace("Voice", "Voicf")
        self.assertTrue(check_grade(self.case, bad))

    def test_junk_and_empty(self):
        self.assertTrue(check_grade(self.case, self.good + " junk"))
        self.assertTrue(check_grade(self.case, ""))

    def test_wrong_placement(self):
        bad = json.loads(self.good)
        for r in bad["vlans"]:
            pass
        bad["vlans"][0]["network_last_octet"] = 0
        bad["vlans"][0]["gateway_last_octet"] = 1
        bad["vlans"][0]["broadcast_last_octet"] = 7
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
