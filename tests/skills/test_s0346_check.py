import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0346" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "site_name": "Harbor Supply Co Branch 2",
    "change_ref": "CHG-20417",
    "change_date": "2026-03-14",
    "project_type": "change_to_existing",
    "devices": [
        {"hostname": "HSC-FW-01", "device_role": "firewall", "ip_address": "10.20.0.1", "change_type": "replaced", "doc_page": "has_page"},
        {"hostname": "HSC-SW-07", "device_role": "switch", "ip_address": "10.20.0.17", "change_type": "installed", "doc_page": "no_page"},
        {"hostname": "HSC-AP-03", "device_role": "access_point", "ip_address": "10.20.0.43", "change_type": "removed", "doc_page": "has_page"},
        {"hostname": "HSC-RT-02", "device_role": "router", "ip_address": "10.20.0.2", "change_type": "no_change", "doc_page": "has_page"},
    ],
}

TEXT = (
    "CHANGE TICKET CHG-20417\nSite: Harbor Supply Co Branch 2\nChange date: 2026-03-14\n"
    "Scope: change to existing installation\n\nDevice work log\n"
    "HSC-FW-01 | firewall | 10.20.0.1 | replaced | existing page\n"
    "HSC-SW-07 | switch | 10.20.0.17 | installed | no page\n"
    "HSC-AP-03 | access point | 10.20.0.43 | removed | existing page\n"
    "HSC-RT-02 | router | 10.20.0.2 | no change | existing page\n"
)


class TestS0346(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["next_review_date"], "2026-06-01")
        self.assertEqual(e["pages_to_create"], 1)
        self.assertEqual(e["pages_to_update"], 2)
        self.assertEqual(e["diagram_update"], "yes")
        self.assertEqual(e["devices"][0]["sections"], ["hardware_inventory", "config_backup", "firewall_rules"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(TEXT, self.good), [])

    def test_year_rollover(self):
        self.assertEqual(ans.next_review("2025-11-03"), "2026-02-01")

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_drop_field(self):
        o = json.loads(self.good)
        del o["diagram_update"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_first_text_x(self):
        o = json.loads(self.good)
        o["change_ref"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_action(self):
        o = json.loads(self.good)
        o["devices"][1]["doc_action"] = "update_page"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_type(self):
        o = json.loads(self.good)
        o["pages_to_create"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_date(self):
        o = json.loads(self.good)
        o["next_review_date"] = "2026-06-14"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_char_change(self):
        o = json.loads(self.good)
        o["devices"][0]["ip_address"] = "10.20.0.2"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_section_order(self):
        o = json.loads(self.good)
        o["devices"][0]["sections"] = ["firewall_rules", "hardware_inventory", "config_backup"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
