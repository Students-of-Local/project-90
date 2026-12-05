import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0427" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")
check_grade = check.check_grade

FACTS = {
    "robot_name": "Weld Cell 4 R2",
    "backup_date": "2025-03-14",
    "backup_mode": "incremental",
    "files": [
        {"file_name": "MAIN_WELD.TP", "kind": "program", "last_modified": "2025-03-10", "last_backup": "2025-03-01"},
        {"file_name": "SYSVARS.SV", "kind": "parameter", "last_modified": "2025-02-20", "last_backup": "2025-03-01"},
        {"file_name": "TOOL_DATA.DT", "kind": "parameter", "last_modified": "2025-03-12", "last_backup": "2025-03-12"},
        {"file_name": "PALLET_A.TP", "kind": "program", "last_modified": "2025-03-02", "last_backup": "never"},
        {"file_name": "IO_CONFIG.IO", "kind": "parameter", "last_modified": "2025-03-13", "last_backup": "2025-03-01"},
    ],
}

INPUT = (
    "ROBOT BACKUP WORKSHEET\nRobot: Weld Cell 4 R2   Controller: R-30iB\n"
    "Backup date: 2025-03-14   Job: incremental backup (changed files only)\n"
    "MAIN_WELD.TP | program | 2025-03-10 | 2025-03-01\n"
    "SYSVARS.SV | parameter | 2025-02-20 | 2025-03-01\n"
    "TOOL_DATA.DT | parameter | 2025-03-12 | 2025-03-12\n"
    "PALLET_A.TP | program | 2025-03-02 | never\n"
    "IO_CONFIG.IO | parameter | 2025-03-13 | 2025-03-01\n"
)


class S0427Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([i["action"] for i in e["items"]], ["back_up", "skip", "skip", "back_up", "back_up"])
        self.assertEqual(e["programs_backed_up"], 2)
        self.assertEqual(e["parameters_backed_up"], 1)

    def test_full_mode(self):
        f = dict(FACTS, backup_mode="full")
        e = ans.answer(f)
        self.assertTrue(all(i["action"] == "back_up" for i in e["items"]))
        self.assertEqual(e["parameters_backed_up"], 3)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check_grade(self.case, self.good + " ok"))

    def test_dropped_field(self):
        bad = dict(self.expected)
        del bad["mode"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_action(self):
        bad = json.loads(self.good)
        bad["items"][1]["action"] = "back_up"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_count(self):
        bad = json.loads(self.good)
        bad["programs_backed_up"] = 3
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_string_number(self):
        bad = json.loads(self.good)
        bad["programs_backed_up"] = "2"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_float_whole_ok_fraction_fails(self):
        ok = json.loads(self.good)
        ok["programs_backed_up"] = 2.0
        self.assertEqual(check_grade(self.case, json.dumps(ok)), [])
        bad = json.loads(self.good)
        bad["programs_backed_up"] = 2.5
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = json.loads(self.good)
        bad["robot"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_char_change(self):
        bad = json.loads(self.good)
        bad["items"][0]["file"] = "MAIN_WELD.TQ"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad2 = json.loads(self.good)
        bad2["backup_date"] = "2025-03-15"
        self.assertTrue(check_grade(self.case, json.dumps(bad2)))

    def test_dropped_item(self):
        bad = json.loads(self.good)
        bad["items"].pop()
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_full_skip(self):
        bad = json.loads(self.good)
        bad["mode"] = "full"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
