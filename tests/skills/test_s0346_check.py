import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0346" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load("check")
ans = load("answer")

FACTS = {"change_ticket": "CHG-4471", "current_revision": 7, "devices": [
    {"hostname": "SW-ACC-01", "action": "reconfigured", "as_built_ip": "10.20.4.11", "as_built_vlan": "130", "documented_ip": "10.20.4.11", "documented_vlan": "120"},
    {"hostname": "AP-LOBBY-02", "action": "installed", "as_built_ip": "10.20.8.42", "as_built_vlan": "200", "documented_ip": "none", "documented_vlan": "none"},
    {"hostname": "RTR-EDGE-09", "action": "removed", "as_built_ip": "none", "as_built_vlan": "none", "documented_ip": "10.20.0.9", "documented_vlan": "10"},
    {"hostname": "SW-ACC-05", "action": "inspected", "as_built_ip": "10.20.4.15", "as_built_vlan": "120", "documented_ip": "10.20.4.15", "documented_vlan": "120"},
]}
TEXT = "CHG-4471 Harbor Supply Co. SW-ACC-01 AP-LOBBY-02 RTR-EDGE-09 SW-ACC-05"
EXP = ans.answer(FACTS)
CASE = {"input": TEXT, "expected": EXP}


class T(unittest.TestCase):
    def test_expected_values(self):
        acts = [e["doc_action"] for e in EXP["entries"]]
        self.assertEqual(acts, ["update_entry", "create_entry", "retire_entry", "no_change"])
        self.assertEqual(EXP["entries"][0]["fields_changed"], "vlan")
        self.assertEqual(EXP["entries_needing_work"], 3)
        self.assertEqual(EXP["new_revision"], 8)
        self.assertEqual(EXP["topology_diagram_update"], "required")

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(EXP)), [])
        self.assertEqual(chk.check_grade(CASE, "```json\n" + json.dumps(EXP) + "\n```"), [])

    def test_bad_fail(self):
        d = json.loads(json.dumps(EXP))
        bads = []
        x = json.loads(json.dumps(EXP)); del x["new_revision"]; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["change_ticket"] = "x"; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["new_revision"] = "8"; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["new_revision"] = 9; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["entries"][0]["fields_changed"] = "ip_address"; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["entries"][3]["doc_action"] = "update_entr"; bads.append(json.dumps(x))
        x = json.loads(json.dumps(EXP)); x["entries"][1]["hostname"] = "AP-LOBBY-03"; bads.append(json.dumps(x))
        bads.append(json.dumps(d) + " extra")
        bads.append("")
        for b in bads:
            self.assertTrue(chk.check_grade(CASE, b), b[:60])


if __name__ == "__main__":
    unittest.main()
