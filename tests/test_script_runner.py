"""Unit tests for staged script execution hygiene, SkillSpec boundary, and legacy renderer pinning."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import load_skill, validate_skill  # noqa: E402
from p90.script_runner import (  # noqa: E402
    CheckResult,
    _private_cache_dir,
    is_frozen_legacy_renderer,
    resolve_internal_script,
    resolve_skill_dir,
    run_checker,
    run_renderer,
    runtime_case_payload,
)
from p90.training import _derive_verified_target, export_training_jsonl  # noqa: E402


def _make_skill_dir(base: Path, sid: str, *, render_py: str, check_py: str, manifest_extra: dict | None = None) -> Path:
    sdir = base / "skills" / sid
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": sid,
        "title": f"Test {sid}",
        "domain": "dev-git",
        "version": "0.1.0",
        "max_params_b": 1.7,
        "max_attempts": 2,
        "bare_prompt": "Return exact output.",
        "renderer": "scripts/render.py",
        **(manifest_extra or {}),
    }
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (sdir / "SKILL.md").write_text(f"# {sid}\n\nFollow rules.\n", encoding="utf-8")
    (sdir / "scripts" / "render.py").write_text(render_py, encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(check_py, encoding="utf-8")
    (sdir / "evals" / "dev.jsonl").write_text('{"id":"secret-dev-1","input":"hi","expected":"OK"}\n', encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text('{"id":"secret-heldout-1","input":"heldout_hi","expected":"SECRET_H"}\n', encoding="utf-8")
    return sdir


class TestP90ScriptRunnerHygiene(unittest.TestCase):
    def test_single_skillspec_boundary_blocks_traversal_symlinks_nulls_and_eval_leaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            outside = troot / "outside.py"
            outside.write_text("print('evil')\n", encoding="utf-8")
            sdir = _make_skill_dir(troot, "safe-skill", render_py="print('ok')\n", check_py="print('PASS')\n")

            with self.assertRaises(ValueError):
                resolve_skill_dir(troot, "..")
            with self.assertRaises(ValueError):
                resolve_skill_dir(troot, "a/b")
            with self.assertRaises(FileNotFoundError):
                resolve_skill_dir(troot, "missing")

            (troot / "skills" / "link-skill").symlink_to(sdir)
            with self.assertRaises(ValueError):
                resolve_skill_dir(troot, "link-skill")

            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "scripts/../scripts/check.py", "checker")
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "../../outside.py", "renderer")
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "/etc/passwd", "checker")
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, None, "checker")

            (sdir / "scripts" / "sym.py").symlink_to(outside)
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "scripts/sym.py", "renderer")

            real_sub = sdir / "scripts" / "real"
            real_sub.mkdir()
            (real_sub / "sub.py").write_text("print('ok')\n", encoding="utf-8")
            (sdir / "scripts" / "alias").symlink_to(real_sub)
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "scripts/alias/sub.py", "checker")

            # Blocking non-string checker: null, missing renderer, symlinked dev.jsonl, and skill_file -> evals/
            mpath = sdir / "manifest.json"
            base_m = json.loads(mpath.read_text(encoding="utf-8"))

            m_null = {**base_m, "checker": None}
            mpath.write_text(json.dumps(m_null), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("safe-skill", troot)

            m_missing_ren = {**base_m, "renderer": "scripts/missing.py"}
            mpath.write_text(json.dumps(m_missing_ren), encoding="utf-8")
            errs = validate_skill("safe-skill", troot)
            self.assertTrue(any("missing renderer script" in e for e in errs), errs)

            m_eval_md = {**base_m, "skill_file": "evals/heldout.jsonl"}
            mpath.write_text(json.dumps(m_eval_md), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("safe-skill", troot)

            mpath.write_text(json.dumps(base_m), encoding="utf-8")
            dev_p = sdir / "evals" / "dev.jsonl"
            dev_p.unlink()
            dev_p.symlink_to(outside)
            with self.assertRaises(ValueError):
                load_skill("safe-skill", troot)

    def test_runtime_and_grade_payload_staging_and_export_relative_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            check_code = (
                "import argparse, json, pathlib, sys\n"
                "ap = argparse.ArgumentParser()\n"
                "ap.add_argument('phase', choices=['runtime', 'grade'])\n"
                "ap.add_argument('--case', required=True)\n"
                "ap.add_argument('--output', required=True)\n"
                "args = ap.parse_args()\n"
                "case = json.loads(pathlib.Path(args.case).read_text())\n"
                "out = pathlib.Path(args.output).read_text().strip()\n"
                "if args.phase == 'runtime':\n"
                "    assert case.get('id') == 'runtime', f'real id leaked: {case!r}'\n"
                "    assert 'expected' not in case and 'ground_truth' not in case\n"
                "    heldout = pathlib.Path(__file__).resolve().parents[1] / 'evals' / 'heldout.jsonl'\n"
                "    assert not heldout.exists()\n"
                "    assert str(pathlib.Path.cwd()) != " + repr(str(ROOT)) + "\n"
                "    sys.exit(0 if out == 'OK' else 1)\n"
                "assert case.get('id') == 'secret-heldout-1'\n"
                "sys.exit(0 if out == str(case['expected']) else 1)\n"
            )
            sdir = _make_skill_dir(troot, "iso-skill", render_py="print('OK')\n", check_py=check_code)
            payload = {"id": "secret-heldout-1", "input": "x", "expected": "SECRET_H", "ground_truth": "G"}
            self.assertEqual(runtime_case_payload(payload), {"id": "runtime", "input": "x"})

            rt = run_checker(sdir / "scripts" / "check.py", "runtime", payload, "OK")
            self.assertTrue(rt.passed, rt.output)
            gr = run_checker(sdir / "scripts" / "check.py", "grade", payload, "SECRET_H")
            self.assertTrue(gr.passed, gr.output)
            self.assertFalse(run_checker(sdir / "scripts" / "check.py", "runtime", payload, "BAD").passed)

            # export_training_jsonl works cleanly with relative root='.' (no relative_to ValueError)
            shutil.copytree(ROOT / "registry", troot / "registry")
            out_jsonl = troot / "out.jsonl"
            orig_cwd = os.getcwd()
            try:
                os.chdir(troot)
                summary = export_training_jsonl(["iso-skill"], out_jsonl, root=Path("."))
            finally:
                os.chdir(orig_cwd)
            self.assertEqual(summary["records_total"], 1)

    def test_legacy_renderer_waiver_is_digest_pinned_without_path_file_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            # Symlinked private cache directory is rejected
            bad_cache = troot / "bad_cache"
            target_dir = troot / "target"
            target_dir.mkdir()
            bad_cache.symlink_to(target_dir)
            with self.assertRaises(PermissionError):
                _private_cache_dir(bad_cache)

            render_code = (
                "import argparse, json, pathlib\n"
                "ap = argparse.ArgumentParser()\n"
                "ap.add_argument('--input', required=True)\n"
                "ap.add_argument('--case', default=None)\n"
                "args = ap.parse_args()\n"
                "if args.case:\n"
                "    print('CASE:' + pathlib.Path(args.case).read_text())\n"
                "else:\n"
                "    print(pathlib.Path(args.input).read_text().strip())\n"
            )
            sdir = _make_skill_dir(
                troot,
                "spoof-cc",
                render_py=render_code,
                check_py="print('PASS')\n",
                manifest_extra={"id": "conventional-commit"},
            )
            rr = run_renderer(sdir / "scripts" / "render.py", "OK", {"id": "c1", "input": "x", "expected": "E"})
            self.assertEqual(rr.output, "OK")

            # Official conventional-commit renderer receives --case even from an isolated checkout/copy
            cc_copy = troot / "worktree" / "skills" / "conventional-commit"
            shutil.copytree(ROOT / "skills" / "conventional-commit", cc_copy)
            cc_r = cc_copy / "scripts" / "render.py"
            self.assertTrue(is_frozen_legacy_renderer("conventional-commit", cc_r))
            docs_diff = "diff --git a/README.md b/README.md\nindex 1..2 100644\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-a\n+b\n"
            cc_raw = json.dumps({"type": "feat", "scope": "docs", "subject": "update guide", "breaking": False, "breaking_note": ""})
            cc_out = run_renderer(cc_r, cc_raw, {"id": "secret-id", "input": docs_diff, "expected": "SHOULD_NOT_APPEAR"})
            self.assertTrue(cc_out.passed, cc_out.output)
            self.assertTrue(cc_out.output.startswith("docs:"), cc_out.output)

            # Tampering invalidates digest check
            cc_r.write_text(cc_r.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")
            self.assertFalse(is_frozen_legacy_renderer("conventional-commit", cc_r))

            spec = load_skill("spoof-cc", troot)
            fake_backend = mock.Mock()
            fake_backend.chat.return_value = ChatResponse(
                content="OK", thinking="", latency_ms=5.0, tokens_in=2, tokens_out=2, tok_per_sec=100.0
            )
            with mock.patch("p90.runner.run_checker", return_value=CheckResult(True, "", 0)):
                rec = run_trial(
                    spec,
                    {"id": "c1", "input": "x", "expected": "OK"},
                    fake_backend,
                    "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                    mode="distilled",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                )
                self.assertEqual(rec.final_output, "OK")
            with mock.patch("p90.training.run_checker", side_effect=[CheckResult(False, "", 1), CheckResult(True, "", 0)]):
                self.assertEqual(_derive_verified_target(spec, {"id": "c1", "input": "x", "expected": "DIFF"}), "DIFF")

    def test_real_rust_compiler_and_runtime_env_isolation(self) -> None:
        if not shutil.which("rustc"):
            self.skipTest("rustc unavailable on host")
        with tempfile.TemporaryDirectory() as tmp:
            rs_path = Path(tmp) / "check.rs"
            rs_path.write_text(
                'use std::env;\n'
                'use std::fs;\n'
                'fn main() {\n'
                '    if option_env!("PWD").is_some() { std::process::exit(8); }\n'
                '    let cwd = env::current_dir().unwrap();\n'
                '    if cwd.join("evals").join("heldout.jsonl").exists() { std::process::exit(9); }\n'
                '    let args: Vec<String> = env::args().collect();\n'
                '    let mut case_p = String::new();\n'
                '    let mut out_p = String::new();\n'
                '    let mut i = 1;\n'
                '    while i < args.len() {\n'
                '        if args[i] == "--case" && i + 1 < args.len() { case_p = args[i + 1].clone(); i += 2; }\n'
                '        else if args[i] == "--output" && i + 1 < args.len() { out_p = args[i + 1].clone(); i += 2; }\n'
                '        else { i += 1; }\n'
                '    }\n'
                '    let c = fs::read_to_string(case_p).unwrap();\n'
                '    let o = fs::read_to_string(out_p).unwrap();\n'
                '    if c.contains("\\"expected\\"") || !c.contains("\\"runtime\\"") { std::process::exit(7); }\n'
                '    if o.trim() == "OK" { std::process::exit(0); }\n'
                '    std::process::exit(1);\n'
                '}\n',
                encoding="utf-8",
            )
            ok = run_checker(rs_path, "runtime", {"id": "real-id", "input": "x", "expected": "SECRET"}, "OK")
            self.assertTrue(ok.passed, f"exit={ok.returncode} out={ok.output}")
            self.assertEqual(ok.returncode, 0)
            bad = run_checker(rs_path, "runtime", {"id": "real-id", "input": "x", "expected": "SECRET"}, "NO")
            self.assertEqual(bad.returncode, 1)


if __name__ == "__main__":
    unittest.main()
