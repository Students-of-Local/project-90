#!/usr/bin/env python3
"""Unit tests for n90-general-ops-02 render.py and check.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n90-general-ops-02"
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


n90_go02_render = _load("n90_general_ops_02_render", RENDER)
n90_go02_check = _load("n90_general_ops_02_check", CHECK)


class TestN90GeneralOps02(unittest.TestCase):
    def test_valid_and_invalid_parity(self):
        cases = [
            {"workflow": "hr-biz-employee-gift-75-tax-cap", "fields": {"gift_cents": 2500}},
            {"workflow": "sec-homelab-runbook-recovery", "fields": {"edges": "a:b|b:a"}},
            {"workflow": "mfg-wwtp-bod-tss-85pct-removal", "fields": {"inf_mg": 200, "eff_mg": 20}},
            {"workflow": "mfg-cwa-316b-intake-screen-fps", "fields": {"gpm": True, "open_sqft": 10}},
            {"workflow": "hr-biz-shared-bank-acct-payroll", "fields": {}},
        ]
        for c in cases:
            self.assertEqual(n90_go02_render.render_payload(c), n90_go02_check.compute_expected(c))

    def test_empty_as_missing_contract(self):
        out = n90_go02_render.render_payload({"workflow": "hr-biz-corp-volunteer-pto-match", "fields": {"vto_hrs": 8, "max_hrs": ""}})
        self.assertEqual(out, {"task_id": "hr-biz-corp-volunteer-pto-match", "status": "needs_more_data", "missing": ["max_hrs"]})

    def test_control_chars_rejected(self):
        errs = n90_go02_check.check_runtime({}, json.dumps({"workflow": "sec-home-iot-subnet-firewall", "fields": {"mac_addr": "aa\u0007bb", "port": 80}}))
        self.assertTrue(errs)

    def test_check_runtime_valid_and_bad(self):
        memo = "Subject: Holiday swag/gift-basket shipment CSV to IRC §274(j) $25/$75 safety cap\n- gift_cents: 2000\n"
        self.assertEqual(n90_go02_check.check_runtime({"input": memo}, json.dumps({"workflow": "hr-biz-employee-gift-75-tax-cap", "fields": {"gift_cents": 2000}})), [])
        self.assertTrue(n90_go02_check.check_runtime({"input": memo}, "{bad"))
        self.assertTrue(n90_go02_check.check_runtime({"input": memo}, json.dumps({"workflow": "hr-biz-employee-gift-75-tax-cap", "fields": {"bogus": 1}})))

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
