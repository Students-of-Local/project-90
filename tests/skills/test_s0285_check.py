import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT1 = (
    "Working notes - Harbor Billing Portal - release 3.2.0\n"
    "seq 40 | N-03 | Auth Gateway: run the installer script with the --silent flag\n"
    "seq 10 | N-01 | db-02: must hold 500 concurrent connections (design limit)\n"
    "seq 25 | N-02 | Auth Gateway: FYI nightly backup at 02:00, known issue with slow restore\n"
    "seq 15 | N-04 | db-02: install the db-agent package first\n"
)
FACTS1 = {
    "system_name": "Harbor Billing Portal",
    "release": "3.2.0",
    "entries": [
        {"entry_id": "N-03", "component": "Auth Gateway", "seq": 40, "note_kind": "install_action"},
        {"entry_id": "N-01", "component": "db-02", "seq": 10, "note_kind": "requirement"},
        {"entry_id": "N-02", "component": "Auth Gateway", "seq": 25, "note_kind": "operational_remark"},
        {"entry_id": "N-04", "component": "db-02", "seq": 15, "note_kind": "install_action"},
    ],
}
INPUT2 = (
    "Handover notes - Quillon Depot Tracker - release 1.8\n"
    "seq 5 | A-01 | Scanner Hub: shall sync every 30 seconds\n"
    "seq 9 | A-02 | db-02: for reference, backups run at 02:00\n"
    "seq 7 | A-03 | Label Printer: must print within 2 seconds\n"
)
FACTS2 = {
    "system_name": "Quillon Depot Tracker",
    "release": "1.8",
    "entries": [
        {"entry_id": "A-01", "component": "Scanner Hub", "seq": 5, "note_kind": "requirement"},
        {"entry_id": "A-02", "component": "db-02", "seq": 9, "note_kind": "operational_remark"},
        {"entry_id": "A-03", "component": "Label Printer", "seq": 7, "note_kind": "requirement"},
    ],
}


def make_case(inp, facts):
    return {"input": inp, "expected": answer_mod.answer(facts)}


class S0285Test(unittest.TestCase):
    def setUp(self):
        self.case1 = make_case(INPUT1, FACTS1)
        self.case2 = make_case(INPUT2, FACTS2)

    def test_answer_values(self):
        exp = self.case1["expected"]
        self.assertEqual([e["install_order"] for e in exp["entries"]], [2, 0, 0, 1])
        self.assertEqual(exp["missing_section"], "none")
        self.assertEqual(self.case2["expected"]["missing_section"], "installation_instructions")

    def test_valid_pass(self):
        for case in (self.case1, self.case2):
            out = json.dumps(case["expected"])
            self.assertEqual(check_grade(case, out), [])
            self.assertEqual(check_runtime(case["input"], out), [])

    def test_fenced_pass(self):
        out = "```json\n" + json.dumps(self.case1["expected"]) + "\n```"
        self.assertEqual(check_grade(self.case1, out), [])

    def test_empty(self):
        self.assertTrue(check_grade(self.case1, ""))

    def test_junk_appended(self):
        out = json.dumps(self.case1["expected"]) + " done"
        self.assertTrue(check_grade(self.case1, out))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.case1["expected"])
        del bad["release"]
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["system_name"] = "x"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["design_specification_count"] = "1"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))
        bad = copy.deepcopy(self.case1["expected"])
        bad["entries"] = "none"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))
        bad = copy.deepcopy(self.case1["expected"])
        bad["installation_instructions_count"] = True
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["entries"][0]["component"] = "Auth Gatewax"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))
        bad = copy.deepcopy(self.case1["expected"])
        bad["release"] = "3.2.1"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_install_order_by_position(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["entries"][0]["install_order"] = 1
        bad["entries"][3]["install_order"] = 2
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_wrong_section_consistent(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["entries"][1]["section"] = "system_information"
        bad["design_specification_count"] = 0
        bad["system_information_count"] = 2
        bad["missing_section"] = "design_specification"
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_reordered_entries(self):
        bad = copy.deepcopy(self.case1["expected"])
        bad["entries"].reverse()
        self.assertTrue(check_grade(self.case1, json.dumps(bad)))

    def test_wrong_missing(self):
        bad = copy.deepcopy(self.case2["expected"])
        bad["missing_section"] = "none"
        self.assertTrue(check_grade(self.case2, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
