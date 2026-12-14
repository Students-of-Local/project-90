"""Unit tests for staged script execution hygiene, SkillSpec boundary, and legacy renderer pinning."""
from __future__ import annotations

import errno
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import load_skill, resolve_internal_script, resolve_skill_dir, validate_skill  # noqa: E402
from p90.script_runner import (  # noqa: E402
    CheckResult,
    _private_cache_dir,
    _verify_private_path,
    is_frozen_legacy_renderer,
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
            shutil.copytree(ROOT / "registry", troot / "registry")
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

            mpath = sdir / "manifest.json"
            base_m = json.loads(mpath.read_text(encoding="utf-8"))

            mpath.write_text(json.dumps({**base_m, "checker": None}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("safe-skill", troot)

            # Missing renderer passes load_skill(require_files=False) for validate_skill error aggregation,
            # but fails closed at load_skill(..., require_files=True) and export_training_jsonl.
            mpath.write_text(json.dumps({**base_m, "renderer": "scripts/missing.py"}), encoding="utf-8")
            errs = validate_skill("safe-skill", troot)
            self.assertTrue(any("missing renderer script" in e for e in errs), errs)
            with self.assertRaises(FileNotFoundError):
                load_skill("safe-skill", troot)
            with self.assertRaises(FileNotFoundError):
                export_training_jsonl(["safe-skill"], troot / "out.jsonl", root=troot)

            # Case-insensitive Evals/ block catches Mac/Windows case-variant manifest poisoning
            for bad_doc in ("evals/heldout.jsonl", "Evals/heldout.jsonl", "EVALS/dev.jsonl"):
                mpath.write_text(json.dumps({**base_m, "skill_file": bad_doc}), encoding="utf-8")
                with self.assertRaises(ValueError, msg=bad_doc):
                    load_skill("safe-skill", troot)

            mpath.write_text(json.dumps(base_m), encoding="utf-8")
            (sdir / "scripts" / "sym.py").symlink_to(outside)
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "scripts/sym.py", "renderer")

            real_sub = sdir / "scripts" / "real"
            real_sub.mkdir()
            (real_sub / "sub.py").write_text("print('ok')\n", encoding="utf-8")
            (sdir / "scripts" / "alias").symlink_to(real_sub)
            with self.assertRaises(ValueError):
                resolve_internal_script(sdir, "scripts/alias/sub.py", "checker")

            dev_p = sdir / "evals" / "dev.jsonl"
            dev_p.unlink()
            dev_p.symlink_to(outside)
            with self.assertRaises(ValueError):
                load_skill("safe-skill", troot)

    def test_runtime_and_grade_isolation_strips_canary_env_and_exports_relative_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            shutil.copytree(ROOT / "registry", troot / "registry")
            check_code = (
                "import argparse, json, os, pathlib, sys\n"
                "for leaked in ('P90_TEST_SECRET', 'PYTHONPATH'):\n"
                "    assert leaked not in os.environ, f'{leaked} leaked into checker env'\n"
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
            render_code = (
                "import argparse, os, pathlib\n"
                "for leaked in ('P90_TEST_SECRET', 'PYTHONPATH'):\n"
                "    assert leaked not in os.environ, f'{leaked} leaked into renderer env'\n"
                "ap = argparse.ArgumentParser()\n"
                "ap.add_argument('--input', required=True)\n"
                "args = ap.parse_args()\n"
                "print(pathlib.Path(args.input).read_text().strip())\n"
            )
            sdir = _make_skill_dir(troot, "iso-skill", render_py=render_code, check_py=check_code)
            payload = {"id": "secret-heldout-1", "input": "x", "expected": "SECRET_H", "ground_truth": "G"}
            self.assertEqual(runtime_case_payload(payload), {"id": "runtime", "input": ""})
            self.assertEqual(runtime_case_payload(payload, include_input=True), {"id": "runtime", "input": "x"})

            with mock.patch.dict(os.environ, {"P90_TEST_SECRET": "top-secret", "PYTHONPATH": "/evil/py", "PWD": str(ROOT)}):
                rt = run_checker(sdir / "scripts" / "check.py", "runtime", payload, "OK")
                self.assertTrue(rt.passed, rt.output)
                gr = run_checker(sdir / "scripts" / "check.py", "grade", payload, "SECRET_H")
                self.assertTrue(gr.passed, gr.output)
                self.assertFalse(run_checker(sdir / "scripts" / "check.py", "runtime", payload, "BAD").passed)
                rr = run_renderer(sdir / "scripts" / "render.py", "OK")
                self.assertTrue(rr.passed, rr.output)

            out_jsonl = troot / "out.jsonl"
            orig_cwd = os.getcwd()
            try:
                os.chdir(troot)
                summary = export_training_jsonl(["iso-skill"], out_jsonl, root=Path("."))
            finally:
                os.chdir(orig_cwd)
            self.assertEqual(summary["records_total"], 1)

    def test_private_cache_security_and_legacy_renderer_waiver(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            # Symlink target permissions (0o755) are NOT mutated on symlink rejection
            target_dir = troot / "target"
            target_dir.mkdir(mode=0o755)
            os.chmod(target_dir, 0o755)
            bad_cache = troot / "bad_cache"
            bad_cache.symlink_to(target_dir)
            with self.assertRaises(PermissionError):
                _private_cache_dir(bad_cache)
            self.assertEqual(stat.S_IMODE(target_dir.stat().st_mode), 0o755)

            # Pre-existing group/world-writable cache dir raises PermissionError without chmod masking
            wide_dir = troot / "wide_cache"
            wide_dir.mkdir()
            os.chmod(wide_dir, 0o777)
            with self.assertRaises(PermissionError):
                _private_cache_dir(wide_dir)

            # Non-regular cached binary entry is rejected via S_ISREG check
            subdir = troot / "bin_as_dir"
            subdir.mkdir(mode=0o700)
            with self.assertRaises(PermissionError):
                _verify_private_path(subdir, expect_dir=False)

            # Default cache_root=None fails closed on symlinked ~/.cache/p90 instead of falling back to /tmp
            fake_home = troot / "fake_home"
            (fake_home / ".cache").mkdir(parents=True)
            (fake_home / ".cache" / "p90").symlink_to(target_dir)
            with mock.patch("pathlib.Path.home", return_value=fake_home):
                with self.assertRaises(PermissionError):
                    _private_cache_dir(None)

            # Spoofed and official legacy renderers
            render_code = (
                "import argparse, pathlib\n"
                "ap = argparse.ArgumentParser()\n"
                "ap.add_argument('--input', required=True)\n"
                "ap.add_argument('--case', default=None)\n"
                "args = ap.parse_args()\n"
                "print(('CASE:' + pathlib.Path(args.case).read_text()) if args.case else pathlib.Path(args.input).read_text().strip())\n"
            )
            sdir = _make_skill_dir(troot, "spoof-cc", render_py=render_code, check_py="print('PASS')\n", manifest_extra={"id": "conventional-commit"})
            self.assertEqual(run_renderer(sdir / "scripts" / "render.py", "OK", {"id": "c1", "input": "x", "expected": "E"}).output, "OK")

            cc_copy = troot / "worktree" / "skills" / "conventional-commit"
            shutil.copytree(ROOT / "skills" / "conventional-commit", cc_copy)
            cc_r = cc_copy / "scripts" / "render.py"
            self.assertTrue(is_frozen_legacy_renderer("conventional-commit", cc_r))
            docs_diff = "diff --git a/README.md b/README.md\nindex 1..2 100644\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-a\n+b\n"
            cc_raw = json.dumps({"type": "feat", "scope": "docs", "subject": "update guide", "breaking": False, "breaking_note": ""})
            cc_out = run_renderer(cc_r, cc_raw, {"id": "secret-id", "input": docs_diff, "expected": "SHOULD_NOT_APPEAR"})
            self.assertTrue(cc_out.passed, cc_out.output)
            self.assertTrue(cc_out.output.startswith("docs:"), cc_out.output)

            cc_r.write_text(cc_r.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")
            self.assertFalse(is_frozen_legacy_renderer("conventional-commit", cc_r))

            spec = load_skill("spoof-cc", troot)
            fake_backend = mock.Mock()
            fake_backend.chat.return_value = ChatResponse(content="OK", thinking="", latency_ms=5.0, tokens_in=2, tokens_out=2, tok_per_sec=100.0)
            with mock.patch("p90.runner.run_checker", return_value=CheckResult(True, "", 0)):
                rec = run_trial(spec, {"id": "c1", "input": "x", "expected": "OK"}, fake_backend, "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M", mode="distilled", seed=1, temperature=0.0, max_tokens=32, max_attempts=1, think=False)
                self.assertEqual(rec.final_output, "OK")
            with mock.patch("p90.training.run_checker", side_effect=[CheckResult(False, "", 1), CheckResult(True, "", 0)]):
                self.assertEqual(_derive_verified_target(spec, {"id": "c1", "input": "x", "expected": "DIFF"}), "DIFF")

    def test_real_rust_compiler_isolation_and_compile_before_payload_write(self) -> None:
        if not shutil.which("rustc"):
            self.skipTest("rustc unavailable on host")
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            cache_dir = troot / "isolated_cache"
            cache_dir.mkdir(mode=0o700)
            with (
                mock.patch("p90.script_runner._private_cache_dir", return_value=cache_dir),
                mock.patch.dict(os.environ, {"P90_TEST_SECRET": "top-secret", "PWD": str(ROOT)}),
            ):
                rs_path = troot / "check.rs"
                rs_path.write_text(
                    'use std::env;\n'
                    'use std::fs;\n'
                    'fn main() {\n'
                    '    if option_env!("PWD").is_some() || option_env!("P90_TEST_SECRET").is_some() { std::process::exit(8); }\n'
                    '    if env::var("P90_TEST_SECRET").is_ok() { std::process::exit(6); }\n'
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

                # Cold compile in grade phase must NOT see ../case.json at compile time
                leak_rs = troot / "leak_compile.rs"
                leak_rs.write_text(
                    'const LEAK: &str = include_str!("../case.json");\n'
                    'fn main() { println!("{}", LEAK); }\n',
                    encoding="utf-8",
                )
                with self.assertRaises(subprocess.CalledProcessError):
                    run_checker(leak_rs, "grade", {"id": "h1", "input": "x", "expected": "SECRET_H"}, "OK")

    def test_private_cache_dir_atomic_umask_and_tempdir_fallback(self) -> None:
        from p90.schema import validate_repo
        from p90.script_runner import _CacheSecurityError, _private_cache_dir, _validate_or_create_private_dir

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            atomic_dir = troot / "atomic_cache"
            old_umask = os.umask(0o002)
            real_mkdir = os.mkdir
            seen_mkdir: list[tuple[Path, int]] = []
            try:
                def spy_mkdir(path, mode=0o777, *args, **kwargs):
                    seen_mkdir.append((Path(path), mode))
                    return real_mkdir(path, mode, *args, **kwargs)

                with mock.patch("os.mkdir", side_effect=spy_mkdir):
                    created = _private_cache_dir(atomic_dir)
                self.assertEqual(created, atomic_dir)
                self.assertEqual(seen_mkdir[-1], (atomic_dir, 0o700))
                self.assertEqual(stat.S_IMODE(atomic_dir.stat().st_mode), 0o700)
            finally:
                os.umask(old_umask)

            # Symlink planted before FileExistsError must fail _verify_private_path before os.chmod runs
            victim = troot / "victim_dir"
            victim.mkdir(mode=0o755)
            victim.chmod(0o755)
            race_link = troot / "race_cache"

            def race_mkdir(path, mode=0o777, *args, **kwargs):
                if Path(path) == race_link:
                    Path(path).symlink_to(victim)
                    raise FileExistsError(errno.EEXIST, "exists")
                return real_mkdir(path, mode, *args, **kwargs)

            with (
                mock.patch("os.mkdir", side_effect=race_mkdir),
                mock.patch("os.chmod") as mocked_chmod,
            ):
                with self.assertRaises(_CacheSecurityError):
                    _validate_or_create_private_dir(race_link)
                mocked_chmod.assert_not_called()
            self.assertEqual(stat.S_IMODE(victim.stat().st_mode), 0o755)

            # Symlinked tempdir fallback resolves tempdir root before ancestor lstat check
            fake_home = troot / "home"
            real_tmp = troot / "real_tmp"
            real_tmp.mkdir(mode=0o700)
            link_tmp = troot / "link_tmp"
            link_tmp.symlink_to(real_tmp)
            orig_validate = _validate_or_create_private_dir
            err = PermissionError(errno.EACCES, "denied")
            with (
                mock.patch("pathlib.Path.home", return_value=fake_home),
                mock.patch("tempfile.gettempdir", return_value=str(link_tmp)),
                mock.patch(
                    "p90.script_runner._validate_or_create_private_dir",
                    side_effect=lambda p: (_ for _ in ()).throw(err)
                    if p == fake_home / ".cache" / "p90" / "fast-bin-cache"
                    else orig_validate(p),
                ),
            ):
                fb = _private_cache_dir(None)
                self.assertEqual(fb.parent, real_tmp.resolve())
                self.assertEqual(stat.S_IMODE(fb.stat().st_mode), 0o700)

            # Explicit skill_id="" bypasses path-derived conventional-commit --case waiver
            cc_copy = troot / "skills" / "conventional-commit"
            shutil.copytree(ROOT / "skills" / "conventional-commit", cc_copy)
            cc_r = cc_copy / "scripts" / "render.py"
            docs_diff = "diff --git a/README.md b/README.md\nindex 1..2 100644\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-a\n+b\n"
            raw = json.dumps({"type": "feat", "scope": "", "subject": "add guide", "breaking": False, "breaking_note": ""})
            res_empty_sid = run_renderer(cc_r, raw, {"id": "c1", "input": docs_diff, "expected": "x"}, skill_id="")
            self.assertTrue(res_empty_sid.passed, res_empty_sid.output)
            self.assertEqual(res_empty_sid.output.strip(), "feat: add guide")

            # validate_repo reports unknown fulfills task IDs even when a skill file is missing
            (troot / "registry").mkdir(parents=True, exist_ok=True)
            (troot / "registry" / "tasks.json").write_text(json.dumps({"tasks": [{"id": "broken-skill"}]}), encoding="utf-8")
            bs = troot / "skills" / "broken-skill"
            (bs / "scripts").mkdir(parents=True, exist_ok=True)
            (bs / "evals").mkdir(parents=True, exist_ok=True)
            (bs / "SKILL.md").write_text("# Broken\n", encoding="utf-8")
            (bs / "scripts" / "check.py").write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
            (bs / "manifest.json").write_text(
                json.dumps({
                    "id": "broken-skill",
                    "title": "Broken",
                    "domain": "dev-git",
                    "version": "0.1.0",
                    "fulfills": ["unknown-task-999"],
                    "max_params_b": 3.0,
                    "max_attempts": 3,
                    "bare_prompt": "x",
                    "checker": "scripts/check.py",
                }),
                encoding="utf-8",
            )
            (bs / "evals" / "dev.jsonl").write_text('{"id":"1","input":"a","expected":"b"}\n', encoding="utf-8")
            errs = validate_repo(troot)
            self.assertTrue(any("unknown-task-999" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
