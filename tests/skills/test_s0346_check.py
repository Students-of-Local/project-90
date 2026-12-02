import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0346" / "scripts"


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
    "change_type": "new_installation",
    "device_name": "sw-hp-03",
    "device_type": "switch",
    "site": "Harbor Point Annex",
    "ip_address": "10.20.4.13",
    "vlan_id": 120,
    "port_count": 24,
    "users_affected": 35,
    "change_date": "2026-03-14",
}
INPUT = (
    "Ticket CHG-5521. Site: Harbor Point Annex. A new installation of switch sw-hp-03 "
    "(management IP 10.20.4.13) was done on 2026-03-14. It has 24 ports in use on VLAN 120. "
    "About 35 users are affected."
)


class TestS0346(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        self.assertEqual(self.expected["doc_action"], "create")
        self.assertEqual(self.expected["approval"], "team_lead_approval")
        f2 = dict(FACTS, change_type="hardware_replacement", users_affected=50)
        a2 = ANSWER.answer(f2)
        self.assertEqual(a2["doc_action"], "update")
        self.assertEqual(a2["approval"], "manager_approval")

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["site"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_field_x_fails(self):
        bad = dict(self.expected, change_type="x")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.expected, vlan_id="120")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.expected, port_count=True)
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        for k, v in (
            ("device_name", "sw-hp-04"),
            ("ip_address", "10.20.4.14"),
            ("change_date", "2026-03-15"),
            ("site", "Harbor Point Anex"),
            ("vlan_id", 121),
            ("port_count", 25),
        ):
            bad = dict(self.expected, **{k: v})
            self.assertTrue(check_grade(self.case, json.dumps(bad)), k)

    def test_wrong_logic_fails(self):
        bad = dict(self.expected, doc_action="update")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.expected, approval="manager_approval")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(self.expected, note="x")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_fix_lines(self):
        bad = dict(self.expected, device_type="hub")
        fixes = check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
