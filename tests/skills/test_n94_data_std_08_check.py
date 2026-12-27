"""Unit tests for n94-data-std-08."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n94-data-std-08"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n94_data_std_08_render_test", "scripts/render.py")
_c = _load("n94_data_std_08_check_test", "scripts/check.py")


class TestN94DataStd08(unittest.TestCase):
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
        # IDNA invalid domains fail closed instead of raising UnicodeError
        for bad_dm in ("a..b", ".example.com", "example.com.", "a" * 64 + ".com"):
            p = {"workflow": "idna-to-ascii", "fields": {"domain": bad_dm}}
            self.assertEqual(_r.render(p)["status"], "invalid", bad_dm)
            self.assertEqual(_c.compute_expected(p)["status"], "invalid", bad_dm)
        # Impossible / mixed calendar dates rejected
        for bad_dt in ("2026-02-31", "2026-04-31", "2025-02-29", "2026/03-15", "0000-01-01"):
            p = {"workflow": "iso8601-date-normalize", "fields": {"date_str": bad_dt}}
            self.assertEqual(_r.render(p)["status"], "invalid", bad_dt)
            self.assertEqual(_c.compute_expected(p)["status"], "invalid", bad_dt)
        # AMQP >255 bytes rejected before DP allocation
        p_big = {"workflow": "std-amqp-routing-key-match", "fields": {"pattern": "a." * 200, "key": "b." * 200}}
        self.assertEqual(_r.render(p_big)["status"], "invalid")
        self.assertEqual(_c.compute_expected(p_big)["status"], "invalid")
        # json-merge-patch only counts keys actually removed
        p_mp = {"workflow": "json-merge-patch", "fields": {"base": "a:1", "patch": "nonexistent:null"}}
        self.assertEqual(_r.render(p_mp)["deleted_n"], 0)
        self.assertEqual(_c.compute_expected(p_mp)["deleted_n"], 0)


if __name__ == "__main__":
    unittest.main()
