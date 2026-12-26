#!/usr/bin/env python3
"""Unit tests for n92-general-ops-01 checker and renderer."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n92-general-ops-01"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod

CHK = _load("n92_general_ops_01_check", SDIR / "scripts" / "check.py")
RND = _load("n92_general_ops_01_render", SDIR / "scripts" / "render.py")

def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

class TestCheck(unittest.TestCase):
    def test_dev_roundtrip_passes(self) -> None:
        for row in _rows(DEV):
            wf, fields = CHK._extract_memo(row["input"])
            raw_ext = json.dumps({"workflow": wf, "fields": fields})
            rendered = RND.render_output({"workflow": wf, "fields": fields})
            self.assertEqual(rendered, row["expected"], row["id"])
            self.assertEqual(CHK.check_runtime(row, raw_ext), [], row["id"])
            self.assertEqual(CHK.check_runtime(row, json.dumps(rendered)), [], row["id"])
            self.assertEqual(CHK.check_grade(row, json.dumps(rendered)), [], row["id"])

    def test_heldout_roundtrip_passes(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl absent")
        for row in _rows(HELDOUT):
            wf, fields = CHK._extract_memo(row["input"])
            rendered = RND.render_output({"workflow": wf, "fields": fields})
            self.assertEqual(rendered, row["expected"], row["id"])
            self.assertEqual(CHK.check_grade(row, json.dumps(rendered)), [], row["id"])

    def test_negative_cases_fail(self) -> None:
        row = _rows(DEV)[0]
        self.assertTrue(CHK.check_runtime(row, ""))
        self.assertTrue(CHK.check_runtime(row, "not-json"))
        self.assertTrue(CHK.check_runtime(row, json.dumps({"workflow": "wrong", "fields": {}})))
        bad = dict(row["expected"])
        bad['unit_count'] = 999
        self.assertTrue(CHK.check_runtime(row, json.dumps(bad)))
        self.assertTrue(CHK.check_grade(row, json.dumps(bad)))
        self.assertEqual(RND.render_output({"workflow": 'std-iiif-presentation-v3-lint', "fields": {'canvases': True, 'annotations': 2}})["status"], "invalid")
        self.assertTrue(CHK.check_runtime({"input": "Subject: Unknown\n"}, json.dumps({"workflow": 'std-iiif-presentation-v3-lint', "fields": {}})))
        self.assertTrue(CHK.check_grade({"input": "Memo - Unknown\n", "expected": row["expected"]}, json.dumps(row["expected"])))

    def test_cli_modes(self) -> None:
        row = _rows(DEV)[0]
        with tempfile.TemporaryDirectory() as td:
            cp = Path(td) / "case.json"
            op = Path(td) / "out.json"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(json.dumps(row["expected"]), encoding="utf-8")
            self.assertEqual(CHK.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(CHK.main(["grade", "--case", str(cp), "--output", str(op)]), 0)
            op.write_text("{}", encoding="utf-8")
            self.assertEqual(CHK.main(["runtime", "--case", str(cp), "--output", str(op)]), 1)

if __name__ == "__main__":
    unittest.main()
