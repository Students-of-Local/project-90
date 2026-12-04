import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / "skills" / "s0346"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, SK / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s0346_check", "scripts/check.py")
ans = _load("s0346_answer", "scripts/answer.py")
manifest = json.loads((SK / "manifest.json").read_text(encoding="utf-8"))


def make_input(f):
    lines = ["WORK ORDER " + f["change_ref"], "Documentation: " + f["document_title"] + ", Rev " + str(f["existing_revision"]), "FIELD SHEET"]
    for d in f["devices"]:
        lines.append(" ".join([d["hostname"], d["device_type"], d["field_ip"], d["field_port"], "VLAN " + str(d["field_vlan"]), d["device_status"], d["test_result"]]))
    lines.append("EXISTING DOC")
    for d in f["devices"]:
        lines.append(" ".join([d["hostname"], d["doc_ip"], d["doc_port"], d["doc_vlan"]]))
    return chr(10).join(lines)


class TestS0346(unittest.TestCase):
    def cases(self):
        out = []
        for f in manifest["facts_examples"]:
            out.append({"input": make_input(f), "expected": ans.answer(f), "facts": f})
        return out

    def test_valid_pass(self):
        for c in self.cases():
            self.assertEqual(check.check_grade(c, json.dumps(c["expected"])), [])
            self.assertEqual(check.check_runtime(c["input"], json.dumps(c["expected"], indent=1)), [])

    def test_answer_rules(self):
        a = ans.answer(manifest["facts_examples"][0])
        acts = [e["entry_action"] for e in a["entries"]]
        self.assertEqual(acts, ["keep_entry", "update_entry", "retire_entry", "add_entry"])
        self.assertEqual(a["entries"][1]["changed_fields"], ["mgmt_ip", "vlan"])
        self.assertEqual(a["entries"][1]["doc_label"], "planned_unverified")
        self.assertEqual(a["new_revision"], 4)
        b = ans.answer(manifest["facts_examples"][1])
        self.assertEqual(b["doc_action"], "create_new")
        self.assertEqual(b["new_revision"], 1)
        self.assertEqual(b["entries"][1]["doc_label"], "planned_unverified")

    def test_bad_outputs_fail(self):
        for c in self.cases():
            good = c["expected"]
            bads = []
            b = copy.deepcopy(good); del b["new_revision"]; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["change_ref"] = "x"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["vlan"] = str(b["entries"][0]["vlan"]); bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["vlan"] = b["entries"][0]["vlan"] + 1; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][-1]["doc_label"] = "as_built" if good["entries"][-1]["doc_label"] != "as_built" else "planned_unverified"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"].reverse(); bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["sections_to_revise"] = []; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["mgmt_ip"] = b["entries"][0]["mgmt_ip"][:-1] + "9"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["extra"] = 1; bads.append(json.dumps(b))
            bads.append(json.dumps(good) + " junk")
            bads.append("")
            for bad in bads:
                self.assertTrue(check.check_grade(c, bad), bad[:80])

    def test_runtime_flags_inconsistency(self):
        c = self.cases()[0]
        b = copy.deepcopy(c["expected"])
        b["entries"][0]["changed_fields"] = ["vlan"]
        self.assertTrue(check.check_runtime(c["input"], json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
