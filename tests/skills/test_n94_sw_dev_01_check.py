"""Unit tests for n94-sw-dev-01."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n94-sw-dev-01"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n94_sw_dev_01_render_test", "scripts/render.py")
_c = _load("n94_sw_dev_01_check_test", "scripts/check.py")


class TestN94SwDev01(unittest.TestCase):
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
        # Shell/argument injection vectors rejected (security-blast-F1)
        bad_cmds = [
            {"workflow": "awk-transform-synth", "fields": {"sep": "';id;#'", "col": 1}},
            {"workflow": "find-fd-query-argv", "fields": {"ext": "py;id", "max_depth": 2}},
            {"workflow": "httpie-curl-har-replay", "fields": {"method": "GET;id", "url": "https://api.ex.org"}},
            {"workflow": "httpie-curl-har-replay", "fields": {"method": "GET", "url": "https://api.ex.org;id"}},
            {"workflow": "journalctl-query-argv", "fields": {"unit": "nginx; id", "prio": "err"}},
            {"workflow": "ripgrep-glob-cmd", "fields": {"glob": "*.rs --pre=sh", "pat": "TODO"}},
            {"workflow": "sec-dig-dns-diag-argv", "fields": {"name": "ex.org;id", "rtype": "A"}},
        ]
        for bc in bad_cmds:
            self.assertEqual(_r.render(bc)["status"], "invalid", bc)
            self.assertEqual(_c.compute_expected(bc)["status"], "invalid", bc)
        # R3 fixes: tab separator allowed, rg POSIX-quoted, port/pages/host validated
        tab = _r.render({"workflow": "awk-transform-synth", "fields": {"sep": "\\t", "col": 2}})
        self.assertEqual(tab, {"task_id": "awk-transform-synth", "status": "valid", "awk_cmd": "awk -F'\\t' '{print $2}'"})
        self.assertEqual(_c.compute_expected({"workflow": "awk-transform-synth", "fields": {"sep": "\\t", "col": 2}}), tab)
        rg_star = _r.render({"workflow": "ripgrep-glob-cmd", "fields": {"glob": "*", "pat": "*"}})
        self.assertEqual(rg_star["rg_cmd"], "rg -g '*' -- '*'")
        self.assertEqual(_c.compute_expected({"workflow": "ripgrep-glob-cmd", "fields": {"glob": "*", "pat": "*"}}), rg_star)
        for bad_more in (
            {"workflow": "httpie-curl-har-replay", "fields": {"method": "GET", "url": "https://api.ex.org:99999/items"}},
            {"workflow": "httpie-curl-har-replay", "fields": {"method": "GET", "url": "https://api.ex.org/items/[1-9]*"}},
            {"workflow": "ripgrep-glob-cmd", "fields": {"glob": "*.rs", "pat": "TODO;id"}},
            {"workflow": "ripgrep-glob-cmd", "fields": {"glob": "*.rs", "pat": "--pre=sh"}},
            {"workflow": "journalctl-query-argv", "fields": {"unit": "-nginx", "prio": "err"}},
            {"workflow": "journalctl-query-argv", "fields": {"unit": "nginx", "prio": "bogus"}},
            {"workflow": "sec-dig-dns-diag-argv", "fields": {"name": "-ex.org", "rtype": "A"}},
            {"workflow": "sec-dig-dns-diag-argv", "fields": {"name": "a..b.org", "rtype": "A"}},
            {"workflow": "qpdf-pdf-ops-argv", "fields": {"op": "rotate", "pages": "--decrypt; id"}},
            {"workflow": "sec-doh-dot-kdig-test", "fields": {"proto": "dot", "host": "dns.ex.org; id"}},
        ):
            self.assertEqual(_r.render(bad_more)["status"], "invalid", bad_more)
            self.assertEqual(_c.compute_expected(bad_more)["status"], "invalid", bad_more)


if __name__ == "__main__":
    unittest.main()
