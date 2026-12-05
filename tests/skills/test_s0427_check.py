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

FACTS = {
    "robot": "Weld Cell 4 R2",
    "run_date": "2025-06-12",
    "mode": "incremental",
    "last_backup_date": "2025-05-29",
    "interval_days": 14,
    "free_space_kb": 1500,
    "retain_count": 3,
    "files": [
        {"name": "SEAM_A1.TP", "size_kb": 420, "modified": "2025-06-02"},
        {"name": "SEAM_A2.TP", "size_kb": 388, "modified": "2025-05-20"},
        {"name": "SYSVARS.SV", "size_kb": 512, "modified": "2025-06-10"},
        {"name": "ERR_HIST.LOG", "size_kb": 900, "modified": "2025-06-11"},
        {"name": "DIN_MAP.io", "size_kb": 64, "modified": "2025-05-29"},
    ],
    "existing_sets": [
        {"name": "BK_2025-04-30", "created": "2025-04-30"},
        {"name": "BK_2025-05-15", "created": "2025-05-15"},
        {"name": "BK_2025-05-29", "created": "2025-05-29"},
    ],
}

INPUT = (
    "ROBOT BACKUP REQUEST - Weld Cell 4 R2\n"
    "Run date: 2025-06-12   Backup type: incremental backup\n"
    "Last backup: 2025-05-29   Schedule: every 14 days\n"
    "Destination free space: 1,500 KB   Keep 3 sets in total\n"
    "SEAM_A1.TP 420 KB 2025-06-02\nSEAM_A2.TP 388 KB 2025-05-20\n"
    "SYSVARS.SV 512 KB 2025-06-10\nERR_HIST.LOG 900 KB 2025-06-11\n"
    "DIN_MAP.io 64 KB 2025-05-29\n"
    "BK_2025-04-30 2025-04-30\nBK_2025-05-15 2025-05-15\nBK_2025-05-29 2025-05-29\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_answer_values(self):
        self.assertEqual(self.exp["total_copy_kb"], 932)
        self.assertEqual(self.exp["next_backup_due"], "2025-06-26")
        self.assertEqual([s["decision"] for s in self.exp["old_sets"]], ["delete", "keep", "keep"])
        self.assertEqual(self.exp["files"][4]["category"], "parameter")
        self.assertEqual(self.exp["files"][4]["action"], "skip_unchanged")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + json.dumps(self.exp) + "\n```"), [])

    def test_full_mode_and_space(self):
        f = json.loads(json.dumps(FACTS))
        f["mode"] = "full"
        f["free_space_kb"] = 1000
        e = ans.answer(f)
        self.assertEqual(e["files_copied"], 4)
        self.assertEqual(e["total_copy_kb"], 1384)
        self.assertEqual(e["space"], "too_large")

    def test_bad_outputs_fail(self):
        good = self.exp
        bads = []
        b = json.loads(json.dumps(good)); b["total_copy_kb"] = 933; bads.append(b)
        b = json.loads(json.dumps(good)); del b["space"]; bads.append(b)
        b = json.loads(json.dumps(good)); b["robot"] = "x"; bads.append(b)
        b = json.loads(json.dumps(good)); b["files"][4]["action"] = "copy"; bads.append(b)
        b = json.loads(json.dumps(good)); b["old_sets"][0]["decision"] = "keep"; bads.append(b)
        b = json.loads(json.dumps(good)); b["next_backup_due"] = "2025-06-27"; bads.append(b)
        b = json.loads(json.dumps(good)); b["files_copied"] = "2"; bads.append(b)
        b = json.loads(json.dumps(good)); b["files"][3]["category"] = "program"; bads.append(b)
        b = json.loads(json.dumps(good)); b["files"] = b["files"][:-1]; bads.append(b)
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        self.assertTrue(check.check_grade(self.case, json.dumps(good) + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "[]"))

    def test_runtime_fix_lines(self):
        b = json.loads(json.dumps(self.exp)); b["files"][2]["category"] = "program"
        fixes = check.check_runtime(INPUT, json.dumps(b))
        self.assertTrue(any(x.startswith("FIX:") for x in fixes))


if __name__ == "__main__":
    unittest.main()
