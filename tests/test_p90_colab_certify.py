"""Prove the Colab certification runner without a network, a VM, or a GPU.

Every test drives `scripts/p90_colab_certify.py` through its real parser and real plan/pack/import
code. Only two seams are replaced: `Shell` (processes) and `Transport` (sockets). A fake shell can
write result JSONs the way `p90 eval --save` and `p90 certify --write-cert` would, so the full
remote flow, the archive, and the local import are all exercised end to end.
"""

from __future__ import annotations

import importlib.util
import sys
import io
import json
import os
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "p90_colab_certify.py"

_spec = importlib.util.spec_from_file_location("p90_colab_certify", SCRIPT)
assert _spec and _spec.loader
mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mod  # dataclasses resolves the module by name
_spec.loader.exec_module(mod)


# --------------------------------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------------------------------


def write_skill(
    root: Path,
    skill: str,
    *,
    cases: int = 10,
    decision_model: str | None = None,
    certified: bool = False,
) -> Path:
    """A minimal, loadable skill: manifest, SKILL.md, checker, dev and held-out cases."""
    skill_dir = root / "skills" / skill
    (skill_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (skill_dir / "evals").mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": skill,
        "title": skill.replace("-", " ").title(),
        "domain": "testing",
        "version": "0.1.0",
        "max_params_b": 3.0,
        "max_attempts": 3,
        "temperature": 0.1,
        "max_tokens": 512,
        "think": False,
        "skill_file": "SKILL.md",
        "checker": "scripts/check.py",
        "runtime_reads_input": False,
        "bare_prompt": "Return one JSON object.",
        "scope": "test fixture",
        "tags": ["test"],
    }
    if decision_model:
        manifest["decision_model"] = decision_model
    (skill_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (skill_dir / "SKILL.md").write_text(
        f"# {skill}\n\nReturn one JSON object.\n", encoding="utf-8"
    )
    (skill_dir / "scripts" / "check.py").write_text(
        "import json, sys\n"
        "def grade(case, output):\n"
        "    return True, 'ok'\n"
        "if __name__ == '__main__':\n"
        "    pass\n",
        encoding="utf-8",
    )
    rows = [
        {"id": f"c{i}", "input": f"in {i}", "expected": {"value": i}}
        for i in range(1, cases + 1)
    ]
    for name in ("dev.jsonl", "heldout.jsonl"):
        (skill_dir / "evals" / name).write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
        )
    if certified:
        write_cert(root, skill, certified=True)
    return skill_dir


def make_repo(tmp: Path, skills=("alpha",), **kwargs) -> Path:
    root = tmp / "repo"
    (root / "registry").mkdir(parents=True, exist_ok=True)
    (root / "registry" / "tasks.json").write_text(
        json.dumps({"tasks": []}) + "\n", encoding="utf-8"
    )
    (root / "skills").mkdir(parents=True, exist_ok=True)
    for skill in skills:
        write_skill(root, skill, **kwargs)
    return root


def evidence(skill: str, mode: str, *, passed: int, total: int, seeds: int = 3) -> dict:
    cases = max(1, total // seeds)
    trials = [
        {
            "case_id": f"c{index % cases + 1}",
            "seed": index % seeds + 1,
            "mode": mode,
            "grade_passed": index < passed,
            "final_output": json.dumps({"value": index}),
        }
        for index in range(total)
    ]
    return {
        "schema_version": "1.0",
        "skill_id": skill,
        "mode": mode,
        "split": "heldout",
        "seeds": seeds,
        "cases_count": cases,
        "model": {
            "model": mod.STUDENT_MODEL,
            "backend": "ollama",
            "parameter_count_b": 1.73,
        },
        "sampling": {"temperature": 0.1, "max_tokens": 512, "think": False},
        "summary": {
            "passed": passed,
            "total": total,
            "failures": total - passed,
            "pass_rate": round(passed / total * 100.0, 2),
            "zero_failures": passed == total,
        },
        "trials": trials,
    }


def write_cert(root: Path, skill: str, *, certified: bool = True) -> Path:
    path = root / "results" / skill / "p90-cert.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "skill_id": skill,
                "certified": certified,
                "security_passed": True,
                "distilled_passed": 30,
                "distilled_total": 30,
                "distilled_failures": 0,
                "reasons": [] if certified else ["gate failed"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


class FakeShell:
    """Records every command. `effect(argv, cwd)` may return a CommandResult or None."""

    def __init__(self, effect=None):
        self.calls: list[dict] = []
        self.popen_calls: list[dict] = []
        self.effect = effect

    def run(self, argv, *, cwd=None, env=None, timeout=None):
        self.calls.append(
            {"argv": list(argv), "cwd": cwd, "env": env, "timeout": timeout}
        )
        if self.effect is not None:
            out = self.effect(list(argv), cwd)
            if out is not None:
                return out
        return mod.CommandResult(list(argv), 0, "", "")

    def popen(self, argv, *, log_path, env=None):
        self.popen_calls.append({"argv": list(argv), "env": env, "log_path": log_path})
        return None

    def argvs(self) -> list[list[str]]:
        return [call["argv"] for call in self.calls]


class FakeTransport:
    def __init__(self, ready: bool = True):
        self.is_ready = ready
        self.posts: list[str] = []

    def get_json(self, url, timeout=15.0):
        return {"models": [{"name": mod.STUDENT_MODEL}]}

    def post_json(self, url, payload, timeout=180.0):
        self.posts.append(url)
        return {"message": {"content": "OK"}}

    def ready(self, url, timeout=3.0):
        return self.is_ready


def p90_eval_effect(passed: int = 30, total: int = 30, cert: bool = True):
    """Write the files `p90 eval --save` and `p90 certify --write-cert` would write."""

    def effect(argv, cwd):
        if cwd is None:
            return None
        cwd = Path(cwd)
        if argv[:4] == [mod.sys.executable, "-m", "p90", "eval"]:
            skill = argv[4]
            mode = argv[argv.index("--mode") + 1]
            if mode == "both":
                for inner in ("bare", "distilled"):
                    path = cwd / "results" / skill / f"heldout_{inner}.json"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(
                        json.dumps(
                            evidence(
                                skill,
                                inner,
                                passed=inner == "distilled" and passed,
                                total=total,
                            )
                        ),
                        encoding="utf-8",
                    )
                return mod.CommandResult(
                    argv,
                    0 if passed == total else 2,
                    f"SUMMARY [{skill} / distilled / heldout]: {passed}/{total}\n",
                    "",
                )
        if argv[:4] == [mod.sys.executable, "-m", "p90", "certify"]:
            skill = argv[4]
            if passed == total and cert:
                write_cert(cwd, skill, certified=True)
                return mod.CommandResult(
                    argv,
                    0,
                    "Result:   P90 CERTIFIED (STAGE 1 SECURITY + STAGE 2 0-FAIL <= 3B)\n",
                    "",
                )
            return mod.CommandResult(
                argv, 2, "Result:   NOT CERTIFIED\n  - failures\n", ""
            )
        return None

    return effect


def run_cli(argv, *, shell=None, transport=None):
    return mod.main(
        argv, shell=shell or FakeShell(), transport=transport or FakeTransport()
    )


def captured(argv, *, shell=None, transport=None) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = run_cli(argv, shell=shell, transport=transport)
    return code, buf.getvalue()


# --------------------------------------------------------------------------------------------------
# selection and plan freezing
# --------------------------------------------------------------------------------------------------


class Selection(unittest.TestCase):
    def test_all_ready_needs_a_heldout_split_and_skips_certified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha", "beta"])
            write_skill(root, "gamma", cases=4)  # too few held-out cases
            write_cert(root, "beta", certified=True)
            (root / "skills" / "_template").mkdir()
            (root / "skills" / "_template" / "manifest.json").write_text(
                "{}", encoding="utf-8"
            )
            self.assertEqual(mod.select_ready_skills(root), ["alpha"])
            self.assertEqual(
                mod.select_ready_skills(root, include_certified=True), ["alpha", "beta"]
            )

    def test_explicit_skills_keep_order_and_reject_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha", "beta"])
            shell = FakeShell()
            code, out = captured(
                ["--repo-root", str(root), "--dry-run", "--skills", "beta", "alpha"],
                shell=shell,
            )
            self.assertEqual(code, 0)
            self.assertLess(out.index("beta"), out.index("alpha"))
            self.assertEqual(
                [c for c in shell.calls if c["argv"][0] != "nvidia-smi"], []
            )
            with self.assertRaises(SystemExit) as caught:
                run_cli(["--repo-root", str(root), "--dry-run", "--skills", "nope"])
            self.assertIn("unknown skill id", str(caught.exception))

    def test_skills_and_all_ready_are_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            with self.assertRaises(SystemExit) as caught:
                run_cli(
                    [
                        "--repo-root",
                        str(root),
                        "--dry-run",
                        "--skills",
                        "alpha",
                        "--all-ready",
                    ]
                )
            self.assertIn("not both", str(caught.exception))

    def test_seeds_below_three_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            with self.assertRaises(SystemExit) as caught:
                run_cli(
                    [
                        "--repo-root",
                        str(root),
                        "--dry-run",
                        "--skills",
                        "alpha",
                        "--seeds",
                        "2",
                    ]
                )
            self.assertIn("--seeds >= 3", str(caught.exception))

    def test_decision_skill_is_deferred_under_all_ready_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha"])
            write_skill(root, "delta", decision_model="d1-2B")
            code, out = captured(["--repo-root", str(root), "--dry-run", "--all-ready"])
            self.assertEqual(code, 0)
            self.assertIn("deferred (not run by this plan):", out)
            self.assertIn("delta: ships a d1-2B decision_model", out)
            self.assertIn("decision:  none", out)

    def test_decision_skill_asked_for_explicitly_is_refused_with_the_fix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha"])
            write_skill(root, "delta", decision_model="d1-2B")
            with self.assertRaises(SystemExit) as caught:
                run_cli(["--repo-root", str(root), "--dry-run", "--skills", "delta"])
            self.assertIn("--decision-cmd", str(caught.exception))


class PlanFreezing(unittest.TestCase):
    def test_plan_records_the_hashes_p90_will_recompute(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan = mod.build_plan(
                root,
                ["alpha"],
                repo_url=mod.DEFAULT_REPO_URL,
                repo_ref="main",
                model=mod.STUDENT_MODEL,
                backend="ollama",
                base_url=mod.OLLAMA_BASE_URL,
                seeds=3,
                decision_model=None,
                decision_url=mod.DECISION_BASE_URL,
                git_sha="a" * 40,
            )
            expected = mod.skill_hashes(root, "alpha")
            self.assertEqual(plan.skills[0].hashes, expected)
            self.assertEqual(
                plan.skills[0].hashes[mod.HASH_KEYS[0]], expected["manifest_sha256"]
            )
            for mandatory in (
                "manifest_sha256",
                "skill_md_sha256",
                "checker_sha256",
                "split_sha256",
                "skill_bundle_sha256",
            ):
                self.assertTrue(plan.skills[0].hashes[mandatory], mandatory)

    def test_hash_keys_match_the_p90_gate(self):
        sys_path = str(ROOT / "src")
        if sys_path not in mod.sys.path:
            mod.sys.path.insert(0, sys_path)
        from p90.catalog import EVIDENCE_PROVENANCE_KEYS

        self.assertEqual(tuple(EVIDENCE_PROVENANCE_KEYS), mod.HASH_KEYS)

    def test_plan_round_trips_through_json_and_base64(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan = mod.build_plan(
                root,
                ["alpha"],
                repo_url=mod.DEFAULT_REPO_URL,
                repo_ref=None,
                model=mod.STUDENT_MODEL,
                backend="ollama",
                base_url=mod.OLLAMA_BASE_URL,
                seeds=3,
                decision_model="d1-2B",
                decision_url=mod.DECISION_BASE_URL,
                git_sha=None,
                deferred=[{"id": "x", "reason": "y"}],
            )
            restored = mod.decode_plan(mod.encode_plan(plan))
            self.assertEqual(restored.to_dict(), plan.to_dict())
            self.assertEqual(restored.deferred, ({"id": "x", "reason": "y"},))

    def test_missing_renderer_is_allowed_but_a_missing_split_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            hashes = mod.skill_hashes(root, "alpha")
            self.assertIsNone(hashes["renderer_sha256"])
            self.assertEqual(mod.missing_hash_reasons(hashes), [])
            hashes["split_sha256"] = None
            self.assertEqual(
                mod.missing_hash_reasons(hashes), ["split_sha256 is absent"]
            )

    def test_ready_gate_matches_the_p90_minimum(self):
        sys_path = str(ROOT / "src")
        if sys_path not in mod.sys.path:
            mod.sys.path.insert(0, sys_path)
        from p90.schema import MIN_HELDOUT_CASES

        self.assertEqual(
            mod.select_ready_skills.__kwdefaults__["min_cases"], MIN_HELDOUT_CASES
        )

    def test_plan_drift_names_the_exact_file_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan = mod.build_plan(
                root,
                ["alpha"],
                repo_url=mod.DEFAULT_REPO_URL,
                repo_ref=None,
                model=mod.STUDENT_MODEL,
                backend="ollama",
                base_url=mod.OLLAMA_BASE_URL,
                seeds=3,
                decision_model=None,
                decision_url=mod.DECISION_BASE_URL,
            )
            self.assertEqual(mod.plan_drift(plan, root), [])
            (root / "skills" / "alpha" / "SKILL.md").write_text(
                "# changed\n", encoding="utf-8"
            )
            drift = mod.plan_drift(plan, root)
            self.assertEqual(len(drift), 2)  # skill_md_sha256 and skill_bundle_sha256
            self.assertTrue(all("alpha:" in line for line in drift))
            self.assertTrue(any("skill_md_sha256" in line for line in drift))


# --------------------------------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------------------------------


class Commands(unittest.TestCase):
    def plan(self, root: Path) -> mod.RunPlan:
        return mod.build_plan(
            root,
            ["alpha"],
            repo_url=mod.DEFAULT_REPO_URL,
            repo_ref=None,
            model=mod.STUDENT_MODEL,
            backend="ollama",
            base_url=mod.OLLAMA_BASE_URL,
            seeds=3,
            decision_model=None,
            decision_url=mod.DECISION_BASE_URL,
        )

    def test_eval_and_certify_match_the_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan = self.plan(root)
            self.assertEqual(
                mod.eval_argv(plan, "alpha"),
                [
                    mod.sys.executable,
                    "-m",
                    "p90",
                    "eval",
                    "alpha",
                    "--mode",
                    "both",
                    "--split",
                    "heldout",
                    "--seeds",
                    "3",
                    "--model",
                    mod.STUDENT_MODEL,
                    "--backend",
                    "ollama",
                    "--base-url",
                    mod.OLLAMA_BASE_URL,
                    "--workers",
                    "1",
                    "--save",
                ],
            )
            self.assertEqual(
                mod.certify_argv("alpha"),
                [mod.sys.executable, "-m", "p90", "certify", "alpha", "--write-cert"],
            )
            self.assertNotIn("--mode", mod.certify_argv("alpha"))
            self.assertEqual(mod.eval_argv(plan, "alpha").count("--split"), 1)

    def test_ollama_serve_env_keeps_parallel_slots_and_no_foreign_secret(self):
        env = mod.ollama_serve_env(
            4,
            base={
                "PATH": "/usr/bin",
                "HOME": "/root",
                "OLLAMA_API_KEY": "should-not-travel",
            },
        )
        self.assertEqual(env["OLLAMA_NUM_PARALLEL"], "4")
        self.assertEqual(env["OLLAMA_HOST"], "127.0.0.1:11434")
        self.assertEqual(env["OLLAMA_MAX_LOADED_MODELS"], "2")
        self.assertEqual(env["OLLAMA_KEEP_ALIVE"], "2h")
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertNotIn("OLLAMA_API_KEY", env)

    def test_llama_server_argv_uses_parallel_slots_and_the_gpu(self):
        argv = mod.llama_server_argv(
            Path("/tmp/llama-server"), Path("/tmp/m.gguf"), port=8080, parallel=4
        )
        self.assertIn("-np", argv)
        self.assertEqual(argv[argv.index("-np") + 1], "4")
        self.assertEqual(argv[argv.index("-ngl") + 1], "99")
        self.assertEqual(argv[argv.index("--port") + 1], "8080")
        self.assertIn("--jinja", argv)

    def test_pick_llama_assets_matches_the_driver_cuda_line(self):
        releases = [
            {
                "tag_name": "v1.1.1",
                "assets": [{"name": "nightly-tag.txt", "browser_download_url": "u0"}],
            },
            {
                "tag_name": "b13171",
                "assets": [
                    {
                        "name": "llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz",
                        "browser_download_url": "cu128",
                    },
                    {
                        "name": "llama-b13171-bin-ubuntu-cuda-13.5-x64.tar.gz",
                        "browser_download_url": "cu135",
                    },
                    {
                        "name": "cudart-llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz",
                        "browser_download_url": "rt128",
                    },
                ],
            },
        ]
        picked = mod.pick_llama_assets(releases, 12)
        self.assertIsNotNone(picked)
        self.assertEqual(picked["tag"], "b13171")
        self.assertEqual(picked["binary"], "cu128")
        self.assertEqual(picked["cudart"], "rt128")
        self.assertEqual(mod.pick_llama_assets(releases, 13)["binary"], "cu135")
        self.assertIsNone(mod.pick_llama_assets([releases[0]], 12))

    def test_clone_argv_handles_branches_tags_and_bare_commits(self):
        self.assertEqual(
            mod.clone_argv("https://github.com/o/r.git", "wave/x", Path("/content/r")),
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--branch",
                "wave/x",
                "https://github.com/o/r.git",
                "/content/r",
            ],
        )
        sha = "4eaeec6a864bca534c76ce52eeba2748a2b62fa5"
        self.assertNotIn(
            "--branch",
            mod.clone_argv("https://github.com/o/r.git", sha, Path("/content/r")),
        )
        self.assertTrue(mod.is_git_sha(sha))
        self.assertFalse(mod.is_git_sha("wave/engines-2026-12-13"))
        self.assertEqual(
            mod.checkout_sha_argv(Path("/content/r"), sha),
            ["git", "-C", "/content/r", "fetch", "--depth", "1", "origin", sha],
        )

    def test_decision_skill_runs_when_a_decision_server_command_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha"])
            write_skill(root, "delta", decision_model="d1-2B")
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--dry-run",
                    "--skills",
                    "delta",
                    "--decision-cmd",
                    "llama-server -m d1-2B-Q4_K_M.gguf --port 8095",
                ]
            )
            self.assertEqual(code, 0)
            self.assertIn("decision:  d1-2B at http://127.0.0.1:8095", out)
            self.assertIn("[decision]   llama-server -m d1-2B-Q4_K_M.gguf", out)
            self.assertIn(
                "[decision]   llama-server -m d1-2B-Q4_K_M.gguf --port 8095",
                out,
            )
            plan = mod.RunPlan(
                created_utc="",
                repo_url="",
                repo_ref=None,
                git_sha=None,
                model=mod.STUDENT_MODEL,
                backend="ollama",
                base_url=mod.OLLAMA_BASE_URL,
                seeds=3,
                decision_model="d1-2B",
                decision_url=mod.DECISION_BASE_URL,
                skills=(),
            )
            self.assertEqual(
                mod.p90_env(root, plan)["P90_DECISION_BASE_URL"], mod.DECISION_BASE_URL
            )

    def test_llama_server_install_uses_the_matching_release_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            releases = [
                {
                    "tag_name": "b13171",
                    "assets": [
                        {
                            "name": "llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz",
                            "browser_download_url": "https://x/llama-cu128.tar.gz",
                        },
                        {
                            "name": "cudart-llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz",
                            "browser_download_url": "https://x/cudart-cu128.tar.gz",
                        },
                    ],
                }
            ]

            class ReleaseTransport(FakeTransport):
                def get_json(self, url, timeout=15.0):
                    return releases

            def effect(argv, cwd):
                if argv[0] == "nvidia-smi":
                    return mod.CommandResult(argv, 0, "Tesla T4, 15360 MiB, 12.8\n", "")
                if argv[0] == "tar":
                    # stand in for the extracted release, which ships llama-server in a subfolder
                    binary = work / "llama" / "build" / "bin" / "llama-server"
                    binary.parent.mkdir(parents=True, exist_ok=True)
                    binary.write_text("#!/bin/sh\n", encoding="utf-8")
                return mod.CommandResult(argv, 0, "", "")

            shell = FakeShell(effect=effect)
            config = mod.build_parser().parse_args(
                ["--skills", "alpha", "--work-dir", str(work)]
            )
            (work / "llama").mkdir(parents=True, exist_ok=True)
            log = mod.RunLog(Path(tmp) / "run.log")
            plan = mod.RunPlan(
                created_utc="",
                repo_url="",
                repo_ref=None,
                git_sha=None,
                model=mod.STUDENT_MODEL,
                backend="llama-server",
                base_url=mod.LLAMA_BASE_URL,
                seeds=3,
                decision_model=None,
                decision_url=mod.DECISION_BASE_URL,
                skills=(),
            )
            with redirect_stdout(io.StringIO()):
                prepared = mod.prepare_llama_server(
                    plan, config, shell, ReleaseTransport(), log
                )
            self.assertIsNotNone(prepared)
            binary, gguf = prepared
            self.assertEqual(binary.name, "llama-server")
            self.assertEqual(gguf.name, mod.STUDENT_GGUF_FILE)
            self.assertTrue(os.access(binary, os.X_OK))
            downloaded = [argv[-1] for argv in shell.argvs() if argv[0] == "curl"]
            self.assertIn("https://x/llama-cu128.tar.gz", downloaded)
            self.assertIn("https://x/cudart-cu128.tar.gz", downloaded)
            self.assertIn(
                mod.hf_resolve_url(mod.STUDENT_GGUF_REPO, mod.STUDENT_GGUF_FILE),
                downloaded,
            )

    def test_onet_skill_prints_its_attempt_log_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha"])
            manifest = json.loads(
                (root / "skills" / "alpha" / "manifest.json").read_text()
            )
            manifest["onet_task_ids"] = ["12345"]
            (root / "skills" / "alpha" / "manifest.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            out_dir = Path(tmp) / "out"
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                ],
                shell=FakeShell(effect=p90_eval_effect()),
            )
            self.assertEqual(code, 0, out)
            self.assertIn("research/frame/attempts/alpha.jsonl", out)
            archive = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0]
            manifest_out, _ = mod.verify_archive_bytes(archive.read_bytes())
            self.assertTrue(manifest_out["skills"][0]["onet"])

    def test_plan_git_sha_only_claims_the_ref_it_was_frozen_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git" / "refs" / "heads" / "wave").mkdir(parents=True)
            (root / ".git" / "HEAD").write_text(
                "ref: refs/heads/wave/x\n", encoding="utf-8"
            )
            sha = "a" * 40
            (root / ".git" / "refs" / "heads" / "wave" / "x").write_text(
                sha + "\n", encoding="utf-8"
            )
            self.assertEqual(mod.local_git_state(root), (sha, "wave/x"))
            self.assertEqual(mod.plan_git_sha(root, None), sha)
            self.assertEqual(mod.plan_git_sha(root, "wave/x"), sha)
            self.assertIsNone(mod.plan_git_sha(root, "main"))
            self.assertEqual(mod.plan_git_sha(root, sha), sha)
            self.assertIsNone(mod.plan_git_sha(Path(tmp) / "nope", None))

    def test_repo_url_with_token_never_lands_in_the_plan(self):
        url = mod.repo_url_with_token("https://github.com/o/r.git", "s3cret")
        self.assertEqual(url, "https://x-access-token:s3cret@github.com/o/r.git")
        self.assertEqual(mod.redact(url, "s3cret").count("s3cret"), 0)
        self.assertEqual(
            mod.repo_url_with_token("https://github.com/o/r.git", None),
            "https://github.com/o/r.git",
        )
        self.assertEqual(
            mod.repo_url_with_token("git@github.com:o/r.git", "s3cret"),
            "git@github.com:o/r.git",
        )


# --------------------------------------------------------------------------------------------------
# dry run, prepare, and no side effects
# --------------------------------------------------------------------------------------------------


class NoSideEffects(unittest.TestCase):
    def test_dry_run_starts_nothing_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            out_dir = Path(tmp) / "out"
            shell = FakeShell(
                effect=lambda argv, cwd: self.fail(f"dry run started {argv}")
            )

            class ExplodingTransport:
                def __getattr__(self, name):
                    raise AssertionError(f"dry run opened a socket via {name}")

            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--dry-run",
                    "--skills",
                    "alpha",
                    "--out-dir",
                    str(out_dir),
                ],
                shell=shell,
                transport=ExplodingTransport(),
            )
            self.assertEqual(code, 0)
            self.assertIn("[eval]", out)
            self.assertIn("--split heldout", out)
            self.assertIn("[certify]", out)
            self.assertIn("colab run --gpu=T4", out)
            self.assertIn("P90_COLAB_PLAN_B64=", out)
            self.assertEqual(
                [c for c in shell.calls if c["argv"][0] != "nvidia-smi"], []
            )
            self.assertEqual(shell.popen_calls, [])
            self.assertFalse(out_dir.exists())

    def test_dry_run_never_prints_an_ambient_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            with mock.patch.dict(
                os.environ, {"OLLAMA_API_KEY": "leaky-value-123"}, clear=False
            ):
                code, out = captured(
                    ["--repo-root", str(root), "--dry-run", "--skills", "alpha"]
                )
            self.assertEqual(code, 0)
            self.assertNotIn("leaky-value-123", out)
            self.assertIn("OLLAMA_NUM_PARALLEL=4", out)

    def test_prepare_writes_the_plan_and_prints_the_colab_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan_path = Path(tmp) / "plan.json"
            shell = FakeShell()
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--prepare",
                    str(plan_path),
                    "--skills",
                    "alpha",
                    "--repo-ref",
                    "wave/test",
                ],
                shell=shell,
            )
            self.assertEqual(code, 0)
            self.assertEqual(
                [c for c in shell.calls if c["argv"][0] != "nvidia-smi"], []
            )
            stored = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertEqual(stored["schema"], mod.PLAN_SCHEMA)
            self.assertEqual(stored["skills"][0]["id"], "alpha")
            self.assertIn("colab run --gpu=T4", out)
            self.assertIn("--repo-ref wave/test", out)
            self.assertIn("--env=P90_COLAB_PLAN_B64=", out)

    def test_prepare_command_carries_the_decision_server_when_the_plan_needs_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), skills=["alpha"])
            write_skill(root, "delta", decision_model="d1-2B")
            plan_path = Path(tmp) / "plan.json"
            cmd = "llama-server -m d1-2B-Q4_K_M.gguf --mmproj mmproj.gguf --port 8095"
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--prepare",
                    str(plan_path),
                    "--skills",
                    "delta",
                    "--decision-cmd",
                    cmd,
                    "--gpu",
                    "L4",
                    "--parallel",
                    "2",
                ]
            )
            self.assertEqual(code, 0)
            stored = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertEqual(stored["decision"]["model"], "d1-2B")
            self.assertIn("colab run --gpu=L4", out)
            self.assertIn("--decision-cmd", out)
            self.assertIn("--mmproj mmproj.gguf", out)
            self.assertIn("--parallel 2", out)

    def test_prepare_plan_reloads_and_keeps_the_same_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            plan_path = Path(tmp) / "plan.json"
            captured(
                [
                    "--repo-root",
                    str(root),
                    "--prepare",
                    str(plan_path),
                    "--skills",
                    "alpha",
                ]
            )
            stored = json.loads(plan_path.read_text(encoding="utf-8"))
            code, out = captured(
                ["--repo-root", str(root), "--dry-run", "--plan", str(plan_path)]
            )
            self.assertEqual(code, 0)
            self.assertIn(
                "bundle=" + stored["skills"][0]["hashes"]["skill_bundle_sha256"][:12],
                out,
            )


# --------------------------------------------------------------------------------------------------
# the remote run
# --------------------------------------------------------------------------------------------------


class RemoteRun(unittest.TestCase):
    def test_eval_then_certify_then_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha", "beta"])
            out_dir = tmp_path / "out"
            shell = FakeShell(effect=p90_eval_effect())
            code, _ = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                    "beta",
                ],
                shell=shell,
            )
            self.assertEqual(code, 0)
            evals = [argv for argv in shell.argvs() if "eval" in argv[:5]]
            certs = [argv for argv in shell.argvs() if "certify" in argv[:5]]
            self.assertEqual(len(evals), 2)
            self.assertEqual(len(certs), 2)
            self.assertEqual([argv[4] for argv in evals], ["alpha", "beta"])
            self.assertEqual([argv[4] for argv in certs], ["alpha", "beta"])
            self.assertIn("--workers", evals[0])
            self.assertEqual(evals[0][evals[0].index("--workers") + 1], "1")
            archives = sorted(out_dir.glob("p90-evidence-*.tar.gz"))
            self.assertEqual(len(archives), 1)
            sidecar = archives[0].with_suffix(archives[0].suffix + ".sha256")
            self.assertTrue(sidecar.is_file())
            self.assertEqual(
                sidecar.read_text(encoding="utf-8").split()[0],
                mod.sha256_file(archives[0]),
            )
            manifest, members = mod.verify_archive_bytes(archives[0].read_bytes())
            self.assertEqual(
                sorted(members),
                [
                    "colab-manifest.json",
                    "results/alpha/heldout_bare.json",
                    "results/alpha/heldout_distilled.json",
                    "results/alpha/p90-cert.json",
                    "results/beta/heldout_bare.json",
                    "results/beta/heldout_distilled.json",
                    "results/beta/p90-cert.json",
                ],
            )
            self.assertEqual(manifest["seeds"], 3)
            self.assertTrue(all(skill["certified"] for skill in manifest["skills"]))
            distilled = next(
                skill for skill in manifest["skills"] if skill["id"] == "alpha"
            )["evidence"]
            self.assertEqual(distilled["heldout_distilled.json"]["passed"], 30)
            self.assertEqual(distilled["heldout_distilled.json"]["failures"], 0)

    def test_archive_is_byte_for_byte_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha"])
            out_dir = tmp_path / "out"
            argv = [
                "--repo-root",
                str(root),
                "--remote-repo",
                str(root),
                "--out-dir",
                str(out_dir),
                "--skip-bootstrap",
                "--skip-server",
                "--skills",
                "alpha",
            ]
            captured(argv, shell=FakeShell(effect=p90_eval_effect()))
            first = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0].read_bytes()
            manifest, members = mod.verify_archive_bytes(first)
            rebuilt = mod.build_archive(
                manifest, _runs_from_manifest(manifest, members)
            )
            self.assertEqual(first, rebuilt)
            self.assertEqual(mod.sha256_bytes(first), mod.sha256_bytes(rebuilt))

    def test_only_files_written_by_this_run_are_packed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha", "beta"])
            # beta's committed evidence predates the run and its eval writes nothing new
            beta = root / "results" / "beta" / "heldout_distilled.json"
            beta.parent.mkdir(parents=True, exist_ok=True)
            beta.write_text(
                json.dumps(evidence("beta", "distilled", passed=30, total=30)),
                encoding="utf-8",
            )
            write_cert(root, "beta")
            pristine = beta.read_bytes()

            def effect(argv, cwd):
                if (
                    argv[:4] == [mod.sys.executable, "-m", "p90", "eval"]
                    and argv[4] == "beta"
                ):
                    return mod.CommandResult(argv, 0, "", "")
                if (
                    argv[:4] == [mod.sys.executable, "-m", "p90", "certify"]
                    and argv[4] == "beta"
                ):
                    return mod.CommandResult(argv, 0, "", "")
                return p90_eval_effect()(argv, cwd)

            out_dir = tmp_path / "out"
            code, _ = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                    "beta",
                ],
                shell=FakeShell(effect=effect),
            )
            self.assertEqual(code, 1)  # beta was not certified by this run
            archive = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0]
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            self.assertEqual([skill["id"] for skill in manifest["skills"]], ["alpha"])
            self.assertFalse(any(name.startswith("results/beta/") for name in members))
            self.assertEqual(beta.read_bytes(), pristine)

    def test_a_failed_eval_skips_certify_and_still_packs_the_failure_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha"])
            out_dir = tmp_path / "out"
            shell = FakeShell(effect=p90_eval_effect(passed=27, total=30))
            code, _ = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                ],
                shell=shell,
            )
            self.assertEqual(code, 1)
            self.assertFalse(any("certify" in argv[:5] for argv in shell.argvs()))
            archive = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0]
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            self.assertNotIn("results/alpha/p90-cert.json", members)
            self.assertEqual(manifest["skills"][0]["status"], "eval-exit-2")

    def test_hash_drift_stops_before_any_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha"])
            plan_path = tmp_path / "plan.json"
            captured(
                [
                    "--repo-root",
                    str(root),
                    "--prepare",
                    str(plan_path),
                    "--skills",
                    "alpha",
                ]
            )
            (root / "skills" / "alpha" / "scripts" / "check.py").write_text(
                "# changed\n", encoding="utf-8"
            )
            out_dir = tmp_path / "out"
            shell = FakeShell()
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--plan",
                    str(plan_path),
                ],
                shell=shell,
            )
            self.assertEqual(code, 2)
            self.assertIn("REFUSING", out)
            self.assertIn("checker_sha256", out)
            self.assertEqual(
                [c for c in shell.calls if c["argv"][0] != "nvidia-smi"], []
            )
            self.assertEqual(list(out_dir.glob("*.tar.gz")), [])

    def test_nothing_new_means_no_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha"])
            out_dir = tmp_path / "out"
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                ],
                shell=FakeShell(),
            )
            self.assertEqual(code, 4)
            self.assertIn("nothing new to pack", out)
            self.assertEqual(list(out_dir.glob("*.tar.gz")), [])

    def test_attempt_budget_refusal_is_reported_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_repo(tmp_path, skills=["alpha"])

            def effect(argv, cwd):
                if argv[:4] == [mod.sys.executable, "-m", "p90", "eval"]:
                    return mod.CommandResult(
                        argv,
                        4,
                        "REFUSING TO RUN EVAL: skill content hash abc already ran on O*NET task 123\n",
                        "",
                    )
                return None

            out_dir = tmp_path / "out"
            shell = FakeShell(effect=effect)
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skills",
                    "alpha",
                ],
                shell=shell,
            )
            self.assertEqual(code, 4)
            self.assertIn("REFUSING TO RUN EVAL", out)
            self.assertFalse(any("certify" in argv[:5] for argv in shell.argvs()))

    def test_skill_concurrency_keeps_one_stream_per_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            skills = ("alpha", "beta", "gamma")
            root = make_repo(tmp_path, skills=list(skills))
            out_dir = tmp_path / "out"
            shell = FakeShell(effect=p90_eval_effect())
            code, out = captured(
                [
                    "--repo-root",
                    str(root),
                    "--remote-repo",
                    str(root),
                    "--out-dir",
                    str(out_dir),
                    "--skip-bootstrap",
                    "--skip-server",
                    "--skill-concurrency",
                    "3",
                    "--skills",
                    *skills,
                ],
                shell=shell,
            )
            self.assertEqual(code, 0, out)
            evals = [
                argv
                for argv in shell.argvs()
                if argv[:4] == [mod.sys.executable, "-m", "p90", "eval"]
            ]
            self.assertEqual(sorted(argv[4] for argv in evals), sorted(skills))
            for argv in evals:
                self.assertEqual(argv[argv.index("--workers") + 1], "1")
            archive = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0]
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            self.assertEqual(
                sorted(skill["id"] for skill in manifest["skills"]), sorted(skills)
            )

    def test_post_verify_runs_the_two_local_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            shell = FakeShell()
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--plan",
                    _write_plan(tmp_path, plan),
                    "--post-verify",
                ],
                shell=shell,
            )
            self.assertEqual(code, 0, out)
            argvs = shell.argvs()
            self.assertIn([mod.sys.executable, "-m", "p90", "verify"], argvs)
            self.assertIn(
                [mod.sys.executable, "-m", "unittest", "tests.test_evidence_replay"],
                argvs,
            )
            verify = next(
                call
                for call in shell.calls
                if call["argv"][:4] == [mod.sys.executable, "-m", "p90", "verify"]
            )
            self.assertIn(str(target / "src"), verify["env"]["PYTHONPATH"])

    def test_post_verify_failure_fails_the_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])

            def effect(argv, cwd):
                if argv[:4] == [mod.sys.executable, "-m", "p90", "verify"]:
                    return mod.CommandResult(
                        argv, 1, "VERIFY FAILED: stale certificate\n", ""
                    )
                return None

            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--plan",
                    _write_plan(tmp_path, plan),
                    "--post-verify",
                ],
                shell=FakeShell(effect=effect),
            )
            self.assertEqual(code, 1)
            self.assertIn("stale certificate", out)


# --------------------------------------------------------------------------------------------------
# packing and importing
# --------------------------------------------------------------------------------------------------


def build_fixture_archive(
    tmp: Path, *, skills=("alpha",), success=True
) -> tuple[Path, Path, mod.RunPlan]:
    root = make_repo(tmp / "run", skills=list(skills))
    out_dir = tmp / "out"
    with redirect_stdout(io.StringIO()):
        run_cli(
            [
                "--repo-root",
                str(root),
                "--remote-repo",
                str(root),
                "--out-dir",
                str(out_dir),
                "--skip-bootstrap",
                "--skip-server",
                "--skills",
                *skills,
            ],
            shell=FakeShell(effect=p90_eval_effect(passed=30 if success else 27)),
        )
    archive = sorted(out_dir.glob("p90-evidence-*.tar.gz"))[0]
    plan = mod.build_plan(
        root,
        list(skills),
        repo_url=mod.DEFAULT_REPO_URL,
        repo_ref=None,
        model=mod.STUDENT_MODEL,
        backend="ollama",
        base_url=mod.OLLAMA_BASE_URL,
        seeds=3,
        decision_model=None,
        decision_url=mod.DECISION_BASE_URL,
    )
    return archive, out_dir, plan


class PackAndImport(unittest.TestCase):
    def test_import_installs_verified_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--sha256-file",
                    str(out_dir / f"{archive.name}.sha256"),
                    "--plan",
                    _write_plan(tmp_path, plan),
                ]
            )
            self.assertEqual(code, 0, out)
            self.assertIn("IMPORT OK", out)
            for name in (
                "heldout_bare.json",
                "heldout_distilled.json",
                "p90-cert.json",
            ):
                self.assertTrue((target / "results" / "alpha" / name).is_file(), name)
            self.assertTrue(any("INSTALLED" in line for line in out.splitlines()))

    def test_second_import_is_identical_not_a_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            args = [
                "--repo-root",
                str(target),
                "--import",
                str(archive),
                "--plan",
                _write_plan(tmp_path, plan),
            ]
            code, out = captured(args)
            self.assertEqual(code, 0, out)
            code, out = captured(args)
            self.assertEqual(code, 0, out)
            self.assertIn("IDENTICAL", out)

    def test_import_refuses_to_overwrite_different_evidence_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            dest = target / "results" / "alpha" / "heldout_distilled.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text('{"different": true}\n', encoding="utf-8")
            args = [
                "--repo-root",
                str(target),
                "--import",
                str(archive),
                "--plan",
                _write_plan(tmp_path, plan),
            ]
            code, out = captured(args)
            self.assertEqual(code, 1)
            self.assertIn("CONFLICT", out)
            self.assertEqual(dest.read_text(encoding="utf-8"), '{"different": true}\n')
            code, out = captured([*args, "--force"])
            self.assertEqual(code, 0, out)
            self.assertEqual(
                json.loads(dest.read_text(encoding="utf-8"))["skill_id"], "alpha"
            )

    def test_tampered_member_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            members["results/alpha/heldout_distilled.json"] = b'{"forged": true}'
            target = make_repo(tmp_path / "target", skills=["alpha"])
            tampered = tmp_path / "tampered.tar.gz"
            tampered.write_bytes(
                mod.build_archive(manifest, _runs_from_manifest(manifest, members))
            )
            code, out = captured(
                ["--repo-root", str(target), "--import", str(tampered)]
            )
            self.assertEqual(code, 1)
            self.assertIn("SHA-256 does not match the manifest", out)
            self.assertFalse(
                (target / "results" / "alpha" / "heldout_distilled.json").exists()
            )

    def test_sidecar_mismatch_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            sidecar = tmp_path / "bad.sha256"
            sidecar.write_text("0" * 64 + "  x.tar.gz\n", encoding="utf-8")
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--sha256-file",
                    str(sidecar),
                ]
            )
            self.assertEqual(code, 1)
            self.assertIn("does not match the sidecar", out)
            self.assertFalse((target / "results").joinpath("alpha").exists())

    def test_import_rejects_traversal_absolute_and_unknown_members(self):
        for bad in (
            "../escape.json",
            "/etc/passwd",
            "results/alpha/dev.jsonl",
            "results/other/x.json",
        ):
            with self.subTest(member=bad):
                manifest = {"schema": mod.EVIDENCE_SCHEMA, "files": []}
                raw = io.BytesIO()
                with tarfile.open(fileobj=raw, mode="w") as tar:
                    for name, payload in (
                        (mod.MANIFEST_MEMBER, json.dumps(manifest).encode()),
                        (bad, b"x"),
                    ):
                        info = tarfile.TarInfo(name)
                        info.size = len(payload)
                        tar.addfile(info, io.BytesIO(payload))
                data = __import__("gzip").compress(raw.getvalue(), mtime=0)
                with self.assertRaises(ValueError):
                    mod.verify_archive_bytes(data)

    def test_import_rejects_a_manifest_that_does_not_list_every_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            manifest["files"] = manifest["files"][:-1]
            data = mod.build_archive(manifest, _runs_from_manifest(manifest, members))
            target = make_repo(tmp_path / "target", skills=["alpha"])
            path = tmp_path / "unlisted.tar.gz"
            path.write_bytes(data)
            code, out = captured(["--repo-root", str(target), "--import", str(path)])
            self.assertEqual(code, 1)
            self.assertIn("does not list", out)

    def test_import_without_a_plan_still_checks_the_local_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            (target / "skills" / "alpha" / "scripts" / "check.py").write_text(
                "# changed locally\n", encoding="utf-8"
            )
            code, out = captured(["--repo-root", str(target), "--import", str(archive)])
            self.assertEqual(code, 1)
            self.assertIn("checker_sha256", out)
            self.assertIn("but this checkout has", out)
            self.assertFalse((target / "results" / "alpha" / "p90-cert.json").exists())

    def test_import_warns_but_installs_when_a_planned_skill_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            wider = mod.RunPlan(
                created_utc=plan.created_utc,
                repo_url=plan.repo_url,
                repo_ref=plan.repo_ref,
                git_sha=plan.git_sha,
                model=plan.model,
                backend=plan.backend,
                base_url=plan.base_url,
                seeds=plan.seeds,
                decision_model=plan.decision_model,
                decision_url=plan.decision_url,
                skills=(
                    *plan.skills,
                    mod.SkillPlan(
                        skill_id="gamma",
                        hashes={key: "0" * 64 for key in mod.HASH_KEYS},
                        cases=10,
                        decision_model=None,
                        certified_before=False,
                    ),
                ),
            )
            target = make_repo(tmp_path / "target", skills=["alpha", "gamma"])
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--plan",
                    _write_plan(tmp_path, wider),
                ]
            )
            self.assertEqual(code, 0, out)
            self.assertIn("gamma: in the plan but absent from the archive", out)
            self.assertIn("WARNING", out)
            self.assertTrue((target / "results" / "alpha" / "p90-cert.json").is_file())

    def test_import_detects_that_the_local_skill_changed_since_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive, out_dir, plan = build_fixture_archive(tmp_path)
            target = make_repo(tmp_path / "target", skills=["alpha"])
            (target / "skills" / "alpha" / "SKILL.md").write_text(
                "# edited here\n", encoding="utf-8"
            )
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--plan",
                    _write_plan(tmp_path, plan),
                ]
            )
            self.assertEqual(code, 1)
            self.assertIn("skill_md_sha256", out)
            code, out = captured(
                [
                    "--repo-root",
                    str(target),
                    "--import",
                    str(archive),
                    "--plan",
                    _write_plan(tmp_path, plan),
                    "--allow-hash-drift",
                ]
            )
            self.assertEqual(code, 0, out)
            self.assertIn("WARNING", out)

    def test_missing_archive_and_empty_archive_are_clear_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            code, out = captured(
                ["--repo-root", str(root), "--import", str(Path(tmp) / "nope.tar.gz")]
            )
            self.assertEqual(code, 1)
            self.assertIn("archive not found", out)

    def test_manifest_and_members_agree_on_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive, out_dir, plan = build_fixture_archive(
                Path(tmp), skills=("alpha", "beta")
            )
            manifest, members = mod.verify_archive_bytes(archive.read_bytes())
            for item in manifest["files"]:
                self.assertEqual(item["bytes"], len(members[item["path"]]))
                self.assertEqual(
                    item["sha256"], mod.sha256_bytes(members[item["path"]])
                )


def _write_plan(tmp: Path, plan: mod.RunPlan) -> str:
    path = tmp / "plan.json"
    path.write_text(json.dumps(plan.to_dict(), indent=2), encoding="utf-8")
    return str(path)


def _runs_from_manifest(manifest: dict, members: dict[str, bytes]) -> list:
    """Rebuild pack inputs from a manifest, keeping every member the caller supplied."""
    runs = []
    by_skill: dict[str, dict[str, bytes]] = {}
    for name, payload in members.items():
        if name == mod.MANIFEST_MEMBER:
            continue
        skill = name.split("/")[1]
        by_skill.setdefault(skill, {})[name.split("/")[-1]] = payload
    hashes = {key: ("x" if key != "renderer_sha256" else None) for key in mod.HASH_KEYS}
    for skill_id, files in sorted(by_skill.items()):
        plan = mod.SkillPlan(
            skill_id=skill_id,
            hashes=hashes,
            cases=10,
            decision_model=None,
            certified_before=False,
        )
        run = mod.SkillRun(skill_id=skill_id, skill=plan)
        run.files = files
        runs.append(run)
    return runs


# --------------------------------------------------------------------------------------------------
# integration against the real checkout (read only)
# --------------------------------------------------------------------------------------------------


class RealCheckout(unittest.TestCase):
    def test_a_committed_skill_freezes_the_hashes_p90_recomputes(self):
        sys_path = str(ROOT / "src")
        if sys_path not in mod.sys.path:
            mod.sys.path.insert(0, sys_path)
        from p90.catalog import skill_evidence_hashes
        from p90.schema import load_skill

        plan = mod.build_plan(
            ROOT,
            ["conventional-commit"],
            repo_url=mod.DEFAULT_REPO_URL,
            repo_ref="main",
            model=mod.STUDENT_MODEL,
            backend="ollama",
            base_url=mod.OLLAMA_BASE_URL,
            seeds=3,
            decision_model=None,
            decision_url=mod.DECISION_BASE_URL,
        )
        expected = skill_evidence_hashes(load_skill("conventional-commit", ROOT))
        for key in mod.HASH_KEYS:
            self.assertEqual(plan.skills[0].hashes[key], expected[key], key)

    def test_dry_run_on_the_real_checkout_exits_zero(self):
        code, out = captured(["--dry-run", "--skills", "conventional-commit"])
        self.assertEqual(code, 0)
        self.assertIn("conventional-commit", out)
        self.assertIn("--mode both --split heldout --seeds 3", out)


if __name__ == "__main__":
    unittest.main()
