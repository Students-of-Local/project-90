"""tools/decision_ab.py (experiment only): distilled vs hybrid arms on a copy of a family's dev and validation rows.

No network: a local http.server on 127.0.0.1 stands in for the decision server, and a fake backend for the student.
"""
from __future__ import annotations

import builtins
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tests.factory_family_fixtures import test_sandbox  # noqa: E402
from tests.test_decision import SCHEMA, FakeStudent, dev_rows, start_server, write_skill  # noqa: E402

TOOL = ROOT / "tools" / "decision_ab.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("decision_ab", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class DecisionAB(unittest.TestCase):
    def test_case14_runs_on_a_copy_and_never_opens_heldout(self) -> None:
        tool = load_tool()
        server = start_server(self)
        with tempfile.TemporaryDirectory() as tmp:
            worktree, outdir = Path(tmp) / "wt", Path(tmp) / "out"
            sdir = write_skill(worktree, "fam", SCHEMA, {"dev.jsonl": dev_rows(2), "validation.jsonl": dev_rows(1, "v"),
                                                         "heldout.jsonl": dev_rows(4, "h")})
            planted = os.path.realpath(sdir / "evals" / "heldout.jsonl")
            before = snapshot(worktree)
            touched: list[str] = []

            def guard(real):
                def wrapped(file, *args, **kwargs):
                    if isinstance(file, (str, bytes, os.PathLike)) and os.path.realpath(os.fsdecode(file)) == planted:
                        touched.append(real.__name__)
                        raise AssertionError("the held-out file was opened")
                    return real(file, *args, **kwargs)
                return wrapped

            def guard_method(real):
                def wrapped(self, *args, **kwargs):
                    if os.path.realpath(self) == planted:
                        touched.append(real.__name__)
                        raise AssertionError("the held-out file was opened")
                    return real(self, *args, **kwargs)
                return wrapped

            out = io.StringIO()
            with mock.patch("p90.runner.LocalBackend", FakeStudent), \
                    mock.patch.object(builtins, "open", guard(builtins.open)), \
                    mock.patch.object(io, "open", guard(io.open)), \
                    mock.patch.object(os, "open", guard(os.open)), \
                    mock.patch.object(Path, "open", guard_method(Path.open)), \
                    mock.patch.object(Path, "read_text", guard_method(Path.read_text)), \
                    mock.patch.object(Path, "read_bytes", guard_method(Path.read_bytes)), \
                    contextlib.redirect_stdout(out):
                code = tool.main(["--root", str(worktree), "--family", "fam", "--decision-url", server.url,
                                  "--seeds", "2", "--workers", "2", "--out", str(outdir / "ab.json")],
                                 sandbox=test_sandbox)
            self.assertEqual(code, 0)
            self.assertEqual(touched, [])
            self.assertEqual(snapshot(worktree), before)
            report = json.loads((outdir / "ab.json").read_text(encoding="utf-8"))
        self.assertEqual(report["cases"], 3)  # dev rows then validation rows, no held-out rows
        self.assertEqual(report["decision_fields"], ["status", "ok"])
        distilled, hybrid = report["arms"]
        self.assertEqual(distilled["arm"], "distilled")
        self.assertEqual((distilled["trials"], distilled["failures"]), (6, 6))
        self.assertEqual(distilled["failures_naming_decision_field"], 6)
        self.assertEqual(distilled["field_accuracy"]["status"], {"match": 0, "total": 6, "share": 0.0})
        self.assertEqual(distilled["field_accuracy"]["ok"], {"match": 0, "total": 6, "share": 0.0})
        self.assertEqual(hybrid["decision_url"], server.url)
        self.assertEqual((hybrid["trials"], hybrid["failures"]), (6, 0))
        self.assertEqual(hybrid["field_accuracy"]["status"], {"match": 6, "total": 6, "share": 1.0})
        self.assertEqual(hybrid["field_accuracy"]["ok"], {"match": 6, "total": 6, "share": 1.0})
        self.assertEqual(len(hybrid["records"]), 6)
        self.assertEqual(sorted({r["body"]["state"] for r in server.requests}), ["row d0", "row d1", "row v0"])
        table = out.getvalue()
        self.assertIn("distilled", table)
        self.assertIn(f"hybrid {server.url}", table)
        self.assertIn("status=1.00 (6/6)", table)

    def test_one_hybrid_arm_per_url_and_min_confidence(self) -> None:
        tool = load_tool()
        first, second = start_server(self), start_server(self)
        with tempfile.TemporaryDirectory() as tmp:
            worktree = Path(tmp) / "wt"
            write_skill(worktree, "fam", SCHEMA, {"dev.jsonl": dev_rows(2)})
            out_path = Path(tmp) / "ab.json"
            with mock.patch("p90.runner.LocalBackend", FakeStudent), contextlib.redirect_stdout(io.StringIO()):
                code = tool.main(["--root", str(worktree), "--family", "fam", "--decision-url", first.url,
                                  "--decision-url", second.url, "--min-confidence", "0", "--min-confidence", "0.99",
                                  "--seeds", "1", "--workers", "1", "--out", str(out_path)], sandbox=test_sandbox)
            report = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        arms = report["arms"]
        self.assertEqual(len(arms), 5)
        self.assertEqual([(a["decision_url"], a["min_confidence"]) for a in arms[1:]],
                         [(first.url, 0.0), (first.url, 0.99), (second.url, 0.0), (second.url, 0.99)])
        self.assertEqual([a["arm"] for a in arms[1:]],
                         [f"hybrid {first.url} min_conf=0", f"hybrid {first.url} min_conf=0.99",
                          f"hybrid {second.url} min_conf=0", f"hybrid {second.url} min_conf=0.99"])
        self.assertEqual([a["failures"] for a in arms], [2, 0, 2, 0, 2])  # status confidence 0.97 < 0.99
        self.assertNotIn("decisions", arms[0]["records"][0])
        self.assertEqual(arms[2]["records"][0]["decisions"]["status"], {"value": "c", "confidence": 0.97})

    def test_tool_has_no_split_option_and_names_no_heldout_file(self) -> None:
        source = TOOL.read_text(encoding="utf-8")
        self.assertNotIn("--split", source)
        self.assertNotIn("heldout_path", source)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            load_tool().main(["--root", ".", "--family", "x", "--decision-url", "u", "--split", "heldout"])


if __name__ == "__main__":
    unittest.main()
