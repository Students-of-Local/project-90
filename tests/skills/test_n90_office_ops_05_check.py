#!/usr/bin/env python3
"""Unit tests for n90-office-ops-05 render.py and check.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n90-office-ops-05"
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


n90_oo05_render = _load("n90_office_ops_05_render", RENDER)
n90_oo05_check = _load("n90_office_ops_05_check", CHECK)


class TestN90OfficeOps05(unittest.TestCase):
    def test_valid_and_invalid_parity(self):
        cases = [
            {"workflow": "ops-media-ttml-dfxp-to-srt-conv", "fields": {"time_tc": "00:01:23.450"}},
            {"workflow": "ops-media-print-barcode-ean13-svg", "fields": {"isbn13": "978-0-306-40615-7"}},
            {"workflow": "ops-fit-gpx-elevation-grade-csv", "fields": {"elev_m": "100|150|120"}},
            {"workflow": "ops-fit-cycling-gear-ratio-table", "fields": {"front_t": True, "rear_t": 11}},
            {"workflow": "ops-maker-usb-pd-power-budget", "fields": {"sink_w": 65, "charger_pdos": "15|45|100"}},
            {"workflow": "ops-maker-vinyl-plotter-weed-box", "fields": {}},
        ]
        for c in cases:
            self.assertEqual(n90_oo05_render.render_payload(c), n90_oo05_check.compute_expected(c))

    def test_empty_as_missing_contract(self):
        out = n90_oo05_render.render_payload({"workflow": "ops-fit-cycling-gear-ratio-table", "fields": {"front_t": 50, "rear_t": ""}})
        self.assertEqual(out, {"task_id": "ops-fit-cycling-gear-ratio-table", "status": "needs_more_data", "missing": ["rear_t"]})

    def test_control_chars_rejected(self):
        errs = n90_oo05_check.check_runtime({}, json.dumps({"workflow": "ops-media-ttml-dfxp-to-srt-conv", "fields": {"time_tc": "00:00:01.000\u0007"}}))
        self.assertTrue(errs)

    def test_check_runtime_valid_and_bad(self):
        memo = "Subject: Stereo track L/R correlation & phase stats to mono-fold risk audit\n- corr_pct: 85\n"
        self.assertEqual(n90_oo05_check.check_runtime({"input": memo}, json.dumps({"workflow": "ops-media-stereo-to-mono-fold-qa", "fields": {"corr_pct": 85}})), [])
        self.assertTrue(n90_oo05_check.check_runtime({"input": memo}, "{bad"))
        self.assertTrue(n90_oo05_check.check_runtime({"input": memo}, json.dumps({"workflow": "ops-media-stereo-to-mono-fold-qa", "fields": {"bogus": 1}})))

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
