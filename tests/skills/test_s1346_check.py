import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1346" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "DISPATCH PACKET 14\nWork orders\n1. WO-7731 Harbor Ridge Tower, Calloway County\n"
    "2. WO-7732 Pine Gap Tower, Dent County\n3. WO-7733 Mill Creek Tower, Dent County\n"
    "Map export (north at lat >= 41.250, east at lon >= -88.400)\n"
    "TWR-0101 | Harbor Ridge Tower | Calloway County | 41.302 | -88.512 | Active\n"
    "TWR-0102 | Pine Gap Tower | Calloway County | 41.118 | -88.290 | Active\n"
    "TWR-0103 | Pine Gap Tower | Dent County | 41.205 | -88.371 | Decommissioned\n"
    "TWR-0104 | Ash Hollow Tower | Dent County | 41.250 | -88.400 | Active\n"
)

FACTS = {
    "zone_split_lat": 41.25,
    "zone_split_lon": -88.4,
    "work_orders": [
        {"order_no": "WO-7731", "tower_name": "Harbor Ridge Tower", "county": "Calloway County"},
        {"order_no": "WO-7732", "tower_name": "Pine Gap Tower", "county": "Dent County"},
        {"order_no": "WO-7733", "tower_name": "Mill Creek Tower", "county": "Dent County"},
    ],
    "sites": [
        {"site_id": "TWR-0101", "site_name": "Harbor Ridge Tower", "county": "Calloway County", "latitude": 41.302, "longitude": -88.512, "status": "active"},
        {"site_id": "TWR-0102", "site_name": "Pine Gap Tower", "county": "Calloway County", "latitude": 41.118, "longitude": -88.29, "status": "active"},
        {"site_id": "TWR-0103", "site_name": "Pine Gap Tower", "county": "Dent County", "latitude": 41.205, "longitude": -88.371, "status": "decommissioned"},
        {"site_id": "TWR-0104", "site_name": "Ash Hollow Tower", "county": "Dent County", "latitude": 41.25, "longitude": -88.4, "status": "active"},
    ],
}


class TestS1346(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([s["zone"] for s in e["sites"]], ["northwest", "southeast", "southeast", "northeast"])
        self.assertEqual([s["action"] for s in e["sites"]], ["dispatch", "no_order", "hold_inactive", "no_order"])
        self.assertEqual([s["order_line"] for s in e["sites"]], [1, 0, 2, 0])
        self.assertEqual(e["unlocated_orders"], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_whole_float_ok(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"][0]["order_line"] = 1.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " x"))

    def test_wrong_zone_fails(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"][0]["zone"] = "northeast"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_action_fails(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"][2]["action"] = "dispatch"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_string_number_fails(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"][0]["order_line"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(json.dumps(self.expected))
        o["unlocated_orders"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_site_id_changed_fails(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"][1]["site_id"] = "TWR-0109"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_dropped_field_fails(self):
        o = json.loads(json.dumps(self.expected))
        del o["unlocated_orders"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_missing_site_fails(self):
        o = json.loads(json.dumps(self.expected))
        o["sites"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
