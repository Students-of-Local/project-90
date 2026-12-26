#!/usr/bin/env python3
"""Unit tests for n92-office-ops-02 render.py and check.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "n92-office-ops-02"
RENDER_PY = SKILL_DIR / "scripts" / "render.py"
CHECK_PY = SKILL_DIR / "scripts" / "check.py"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


render_mod = _load("n92_office_ops_02_render", RENDER_PY)
check_mod = _load("n92_office_ops_02_check", CHECK_PY)


class TestN92OfficeOps02Check(unittest.TestCase):
    def _run_split(self, path: Path) -> None:
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(rows), 40)
        for case in rows:
            wf, fields = check_mod._parse_memo(case["input"])
            self.assertIsNotNone(wf, case["id"])
            payload = json.dumps({"workflow": wf, "fields": fields})
            rt = check_mod.check_runtime(case, payload)
            self.assertEqual(rt, [], f"{case['id']}: {rt}")
            gr = check_mod.check_grade(case, payload)
            self.assertEqual(gr, [], f"{case['id']}: {gr}")
            res = render_mod.render_payload({"workflow": wf, "fields": fields})
            self.assertEqual(res, case["expected"], f"{case['id']}: render mismatch")

    def test_dev_split(self) -> None:
        self._run_split(DEV)

    def test_heldout_split(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        self._run_split(HELDOUT)

    def test_reject_extra_and_forged_and_empty(self) -> None:
        rows = [json.loads(l) for l in DEV.read_text(encoding="utf-8").splitlines() if l.strip()]
        c = rows[0]
        wf, fields = check_mod._parse_memo(c["input"])
        bad = dict(fields)
        bad["hallucinated"] = 1
        self.assertTrue(check_mod.check_runtime(c, json.dumps({"workflow": wf, "fields": bad})))
        # Forged rendered output fails check_grade via check_runtime
        forged = dict(c["expected"])
        forged["status"] = "invalid"
        self.assertTrue(check_mod.check_grade(c, json.dumps(forged)))
        # Header hijack ignored
        hijack = c["input"] + "\nSubject: Unknown Fake Title\n"
        wf2, _ = check_mod._parse_memo(hijack)
        self.assertEqual(wf2, wf)
        # Pre-header bullet ignored
        pre = "- spoof: 999\n" + c["input"]
        wf3, f3 = check_mod._parse_memo(pre)
        self.assertEqual(wf3, wf)
        self.assertNotIn("spoof", f3)
        # Memo - without colon accepted
        no_colon = c["input"].replace("Subject: ", "Memo - ", 1)
        wf4, f4 = check_mod._parse_memo(no_colon)
        self.assertEqual(wf4, wf)
        self.assertEqual(f4, fields)
        # render.py rejects empty object with exit 1
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "empty.json"
            p.write_text("{}", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(RENDER_PY), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("FIX:", proc.stderr)
        # Unicode Cc/Cf rejected
        self.assertTrue(render_mod._bad_text("a\u200bb"))
        self.assertTrue(check_mod._has_ctrl("a\u202eb"))
        # Empty KV cell rejected
        self.assertIsNone(render_mod._rows(":open", 2))
        self.assertIsNone(check_mod._split_records(":open", 2))



if __name__ == "__main__":
    unittest.main()
