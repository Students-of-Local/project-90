#!/usr/bin/env python3
"""Unit tests for n91-cloud-sec-01 checker and renderer."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "n91-cloud-sec-01"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name: str, path: Path):
    sp = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


CHK = _load("n91_cloud_sec_01_check", SKILL / "scripts" / "check.py")
RND = _load("n91_cloud_sec_01_render", SKILL / "scripts" / "render.py")


class TestN91CloudSec01(unittest.TestCase):
    def test_dev_roundtrip(self) -> None:
        rows = [json.loads(ln) for ln in DEV.read_text().splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, kv = CHK._extract_memo(row["input"])
            self.assertIsNotNone(wf)
            out = RND.render_payload({"workflow": wf, "fields": kv})
            self.assertEqual(out, row["expected"])
            self.assertEqual(CHK.check_grade(row, json.dumps(out)), [])

    def test_heldout_roundtrip(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl excluded")
        rows = [json.loads(ln) for ln in HELDOUT.read_text().splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, kv = CHK._extract_memo(row["input"])
            self.assertIsNotNone(wf)
            out = RND.render_payload({"workflow": wf, "fields": kv})
            self.assertEqual(out, row["expected"])
            self.assertEqual(CHK.check_grade(row, json.dumps(out)), [])

    def test_fail_closed_and_strict_types(self) -> None:
        row = json.loads(DEV.read_text().splitlines()[0])
        self.assertTrue(CHK.check_runtime("Subject: Unknown Title\n", json.dumps({"workflow": "sec-ipam-utilization-report", "fields": {}})))
        self.assertTrue(CHK.check_runtime(row, json.dumps({"workflow": "sec-git-history-secret-triage", "fields": {"leaks": "g1:rot|g2:open", "extra": 1}})))
        self.assertTrue(CHK.check_runtime({"input": "Subject: " + next(k for k, v in CHK.TITLE_MAP.items() if v == "sec-cve-epss-prioritize") + "\n- cvss_x10: 90\n- epss_bp: 100\n- in_kev: true\n"}, json.dumps({"workflow": "sec-cve-epss-prioritize", "fields": {"cvss_x10": 90, "epss_bp": 100, "in_kev": 1}})))
        with tempfile.TemporaryDirectory() as td:
            cf, of = Path(td) / "case.json", Path(td) / "out.json"
            cf.write_text(json.dumps(row))
            of.write_text(json.dumps(row["expected"]))
            proc = subprocess.run([sys.executable, str(SKILL / "scripts" / "check.py"), "grade", "--case", str(cf), "--output", str(of)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
