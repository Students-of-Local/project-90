"""Unit tests for n90-general-ops-06."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n90-general-ops-06"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_go06_r = _load("n90_general_ops_06_render_test", "scripts/render.py")
_go06_c = _load("n90_general_ops_06_check_test", "scripts/check.py")


class TestN90GeneralOps06(unittest.TestCase):
    def test_dev_parity_and_runtime(self) -> None:
        rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, bullets = _go06_c.parse_memo_lines(row["input"])
            self.assertIsNotNone(wf)
            ext = json.dumps({"workflow": wf, "fields": bullets}, separators=(",", ":"))
            self.assertEqual(_go06_c.check_runtime(row, ext), [], row["id"])
            self.assertEqual(_go06_c.check_grade(row, ext), [], row["id"])
            self.assertEqual(_go06_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_go06_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_heldout_parity(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, bullets = _go06_c.parse_memo_lines(row["input"])
            self.assertEqual(_go06_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_go06_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_failure_modes_and_cli(self) -> None:
        row = json.loads(DEV.read_text(encoding="utf-8").splitlines()[0])
        self.assertTrue(_go06_c.check_runtime(row, "bad"))
        self.assertTrue(_go06_c.check_runtime(row, json.dumps({"workflow": "wrong", "fields": {}})))
        self.assertTrue(_go06_c.check_runtime(row, json.dumps({"workflow": "onet-16299-analyze-control-survey-data-adherence", "fields": {"closures_mm": 4, "max_mm": 10}})))
        self.assertTrue(_go06_c.check_runtime(row, json.dumps({"workflow": "onet-16299-analyze-control-survey-data-adherence", "fields": {"closures_mm": "4|8|6", "max_mm": 10, "extra": 1}})))
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            cp.write_text(json.dumps(row), encoding="utf-8")
            wf, bullets = _go06_c.parse_memo_lines(row["input"])
            op.write_text(json.dumps({"workflow": wf, "fields": bullets}), encoding="utf-8")
            self.assertEqual(_go06_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_go06_c.main(["grade", "--case", str(cp), "--output", str(op)]), 0)


if __name__ == "__main__":
    unittest.main()
