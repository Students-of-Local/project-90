#!/usr/bin/env python3
"""Unit tests for n90-office-ops-01 render.py and check.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n90-office-ops-01"
RENDER = SDIR / "scripts" / "render.py"
CHECK = SDIR / "scripts" / "check.py"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


n90_oo01_render = _load("n90_office_ops_01_render", RENDER)
n90_oo01_check = _load("n90_office_ops_01_check", CHECK)


class TestN90OfficeOps01(unittest.TestCase):
    def test_valid_and_invalid_parity(self):
        cases = [
            {"workflow": "ops-email-spf-record-lint", "fields": {"record": "v=spf1 include:a.org +all"}},
            {"workflow": "ops-okr-cascade-weight-check", "fields": {"weights": "50|50"}},
            {"workflow": "ops-project-gantt-critical-path", "fields": {"edges": "a:b|b:a"}},
            {"workflow": "ops-conference-room-conflict", "fields": {"attendees": True, "capacity": 10}},
            {"workflow": "ops-email-mbox-dedupe-msgid", "fields": {}},
        ]
        for c in cases:
            self.assertEqual(n90_oo01_render.render_payload(c), n90_oo01_check.compute_expected(c))

    def test_empty_as_missing_contract(self):
        out = n90_oo01_render.render_payload({"workflow": "ops-email-ics-timezone-repair", "fields": {"tz_name": ""}})
        self.assertEqual(out, {"task_id": "ops-email-ics-timezone-repair", "status": "needs_more_data", "missing": ["tz_name"]})

    def test_control_chars_rejected(self):
        errs = n90_oo01_check.check_runtime({}, json.dumps({"workflow": "ops-email-ics-timezone-repair", "fields": {"tz_name": "UTC\u0007"}}))
        self.assertTrue(errs)

    def test_check_runtime_valid_and_bad(self):
        memo = "Subject: Team OKR hierarchy CSV to 100%-weight conservation & orphan KR audit\n- weights: \"40|30|30\"\n"
        self.assertEqual(n90_oo01_check.check_runtime({"input": memo}, json.dumps({"workflow": "ops-okr-cascade-weight-check", "fields": {"weights": "40|30|30"}})), [])
        self.assertTrue(n90_oo01_check.check_runtime({"input": memo}, "{bad"))
        self.assertTrue(n90_oo01_check.check_runtime({"input": memo}, json.dumps({"workflow": "ops-okr-cascade-weight-check", "fields": {"bogus": 1}})))

    def test_render_cli_rejects_empty_object(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "empty.json"
            p.write_text("{}", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(RENDER), "--input", str(p)], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("FIX:", proc.stdout)

    def test_dev_and_heldout_disjoint(self):
        dev = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(dev), 40)
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        ho = [json.loads(line) for line in HELDOUT.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(ho), 40)
        self.assertFalse({r["input"] for r in dev} & {r["input"] for r in ho})


if __name__ == "__main__":
    unittest.main()
