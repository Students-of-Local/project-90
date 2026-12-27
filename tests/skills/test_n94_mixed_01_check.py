"""Unit tests for n94-mixed-01."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n94-mixed-01"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n94_mixed_01_render_test", "scripts/render.py")
_c = _load("n94_mixed_01_check_test", "scripts/check.py")


class TestN94Mixed01(unittest.TestCase):
    def test_dev_parity_and_runtime(self) -> None:
        rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, bullets = _c.parse_memo_lines(row["input"])
            self.assertIsNotNone(wf)
            ext = json.dumps({"workflow": wf, "fields": bullets}, separators=(",", ":"))
            self.assertEqual(_c.check_runtime(row, ext), [], row["id"])
            self.assertEqual(_c.check_grade(row, ext), [], row["id"])
            self.assertEqual(_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_heldout_parity(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            wf, bullets = _c.parse_memo_lines(row["input"])
            self.assertEqual(_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_fail_closed_and_cli(self) -> None:
        row = json.loads(DEV.read_text(encoding="utf-8").splitlines()[0])
        wf0, b0 = _c.parse_memo_lines(row["input"])
        self.assertTrue(_c.check_runtime(row, "bad"))
        self.assertTrue(_c.check_runtime(row, json.dumps({"workflow": "wrong", "fields": {}})))
        self.assertTrue(_c.check_runtime({"input": "Subject: Unknown"}, json.dumps({"workflow": wf0, "fields": b0})))
        self.assertTrue(_c.check_runtime(row, json.dumps({"workflow": wf0, "fields": dict(b0, extra_x=1)})))
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(json.dumps({"workflow": wf0, "fields": b0}), encoding="utf-8")
            self.assertEqual(_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_c.main(["grade", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_r.main(["--input", str(op)]), 0)
        # Duplicate format specifiers must fail fmt_ok (security-blast-F2)
        po_dup = {"workflow": "xliff-gettext-po-lint", "fields": {"src_fmt": "%s|%s|%d", "dst_fmt": "%s|%d", "nplurals": 2}}
        self.assertEqual(_r.render(po_dup)["fmt_ok"], False)
        self.assertEqual(_c.compute_expected(po_dup)["fmt_ok"], False)
        # Reordered placeholders still pass
        po_ord = {"workflow": "xliff-gettext-po-lint", "fields": {"src_fmt": "%s|%d", "dst_fmt": "%d|%s", "nplurals": 2}}
        self.assertEqual(_r.render(po_ord)["fmt_ok"], True)
        self.assertEqual(_c.compute_expected(po_ord)["fmt_ok"], True)
        # Duplicate JSON keys and NaN rejected (spec-standards-F3 / security-blast-F6)
        self.assertTrue(_c.check_runtime(row, '{"workflow":"fin-gl-retained-earnings-roll","fields":{"prior_re":0,"prior_re":1,"net_inc":2,"div":3,"adj":4}}'))
        self.assertTrue(_c.check_runtime(row, '{"workflow":"fin-gl-retained-earnings-roll","fields":{"prior_re":NaN}}'))
        # Huge integer token fails closed (security-blast-F3)
        big_je = {"workflow": "fin-gl-manual-je-anomaly-audit", "fields": {"amts": "9" * 5000, "is_weekend": False, "sod_break": False}}
        self.assertEqual(_r.render(big_je)["status"], "invalid")
        self.assertEqual(_c.compute_expected(big_je)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
