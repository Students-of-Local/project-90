"""Unit tests for n94-data-std-11."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n94-data-std-11"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n94_data_std_11_render_test", "scripts/render.py")
_c = _load("n94_data_std_11_check_test", "scripts/check.py")


class TestN94DataStd11(unittest.TestCase):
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
        # Leading-zero IPv4 octets rejected as non-strict (security-blast-F1)
        for lip in ("0177.0.0.1", "010.0.0.1", "192.168.01.1"):
            p = {"workflow": "std-ipv4-dotted-quad-validate", "fields": {"ip_str": lip, "is_legacy": False}}
            self.assertEqual(_r.render(p)["strict_v4"], False, lip)
            self.assertEqual(_c.compute_expected(p)["strict_v4"], False, lip)
            self.assertEqual(_r.render(p)["needs_norm"], True, lip)
        # NTP era 1 includes 2**32 offset (spec-standards-F1)
        ntp = {"workflow": "std-ntp-era-timestamp-conv", "fields": {"ntp_sec": 100, "era": 1}}
        self.assertEqual(_r.render(ntp)["unix_sec"], 2085978596)
        self.assertEqual(_c.compute_expected(ntp)["unix_sec"], 2085978596)
        # Prometheus full ASCII metric syntax (security-blast-F8)
        prom = {"workflow": "std-prometheus-openmetrics-lint", "fields": {"metric": "a b;drop", "label_cnt": 0}}
        self.assertEqual(_r.render(prom)["metric_ok"], False)
        self.assertEqual(_c.compute_expected(prom)["metric_ok"], False)
        # Unhashable list fails closed instead of raising TypeError (architect-F1)
        bad_unh = {"workflow": "std-http-www-auth-challenge", "fields": {"scheme": ["Bearer"], "realm": "api"}}
        self.assertEqual(_r.render(bad_unh)["status"], "invalid")
        self.assertEqual(_c.compute_expected(bad_unh)["status"], "invalid")
        # NTP 32-bit overflow, lone surrogate, huge IPv4 octet, non-dict case_obj (R2 fixes)
        self.assertEqual(_r.render({"workflow": "std-ntp-era-timestamp-conv", "fields": {"ntp_sec": 4294967295, "era": 0}})["status"], "valid")
        self.assertEqual(_r.render({"workflow": "std-ntp-era-timestamp-conv", "fields": {"ntp_sec": 4294967296, "era": 0}})["status"], "invalid")
        self.assertEqual(_c.compute_expected({"workflow": "std-ntp-era-timestamp-conv", "fields": {"ntp_sec": 4294967296, "era": 0}})["status"], "invalid")
        self.assertEqual(_r.render({"workflow": "std-jcs-rfc8785-canonicalize", "fields": {"keys_csv": "\ud800|a", "sorted_ok": True}})["status"], "invalid")
        self.assertEqual(_c.compute_expected({"workflow": "std-jcs-rfc8785-canonicalize", "fields": {"keys_csv": "\ud800|a", "sorted_ok": True}})["status"], "invalid")
        self.assertEqual(_r.render({"workflow": "std-ipv4-dotted-quad-validate", "fields": {"ip_str": "9" * 5000 + ".0.0.0", "is_legacy": False}})["strict_v4"], False)
        self.assertTrue(_c.check_grade([], json.dumps({"workflow": wf0, "fields": b0})))


if __name__ == "__main__":
    unittest.main()
