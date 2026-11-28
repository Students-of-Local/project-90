"""Unit tests for `p90 climb` (no external network; in-process fake OpenAI HTTP server)."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.cli import build_parser  # noqa: E402
from p90.climb import (  # noqa: E402
    FrozenContractViolation,
    OpenAITeacher,
    SealedSplitAccess,
    SealedSplitGuard,
    apply_unified_diff,
    assert_no_sealed_instances,
    build_prerendered_dev_pool,
    cluster_failures,
    compute_skill_sha,
    normalize_fail_reason,
    order_trials_fail_fast,
    resolve_dev_split,
    run_bare_baseline,
    run_climb,
    strip_leaked_think,
    verify_pinned_checker,
)
from p90.families_climb import distill_family_skill, materialize_family_skill  # noqa: E402


class FakeOpenAIServer:
    """In-process threaded OpenAI-compatible HTTP server on 127.0.0.1:0."""

    def __init__(
        self,
        responder: Callable[[dict[str, Any], int], tuple[int, dict[str, Any]]],
        *,
        total_slots: int = 4,
        n_ctx: int = 8192,
        model_path: str | None = None,
        model_alias: str = "fake-lfm3-1.7b",
        delay_s: float = 0.0,
    ) -> None:
        self.responder = responder
        self.total_slots = total_slots
        self.n_ctx = n_ctx
        self.model_path = model_path
        self.model_alias = model_alias
        self.delay_s = delay_s

        self._lock = threading.Lock()
        self.in_flight = 0
        self.max_in_flight = 0
        self.chat_requests = 0
        self.props_requests = 0
        self.received_payloads: list[dict[str, Any]] = []

        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, status: int, body: dict[str, Any] | list[Any]) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/props":
                    with outer._lock:
                        outer.props_requests += 1
                    props: dict[str, Any] = {
                        "total_slots": outer.total_slots,
                        "default_generation_settings": {"n_ctx": outer.n_ctx},
                        "model_alias": outer.model_alias,
                    }
                    if outer.model_path is not None:
                        props["model_path"] = outer.model_path
                    self._send_json(200, props)
                elif self.path == "/slots":
                    self._send_json(200, [{"id": i, "n_ctx": outer.n_ctx} for i in range(outer.total_slots)])
                elif self.path == "/v1/models":
                    self._send_json(200, {"data": [{"id": outer.model_alias}]})
                else:
                    self._send_json(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                if self.path != "/v1/chat/completions":
                    self._send_json(404, {"error": "not found"})
                    return
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw_body.decode("utf-8"))

                with outer._lock:
                    outer.chat_requests += 1
                    req_num = outer.chat_requests
                    outer.in_flight += 1
                    if outer.in_flight > outer.max_in_flight:
                        outer.max_in_flight = outer.in_flight
                    outer.received_payloads.append(payload)

                try:
                    if outer.delay_s > 0:
                        time.sleep(outer.delay_s)
                    status, resp_body = outer.responder(payload, req_num)
                finally:
                    with outer._lock:
                        outer.in_flight -= 1

                self._send_json(status, resp_body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> FakeOpenAIServer:
        self._thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def _ok_completion(content: str, *, tokens_out: int = 12, tps: float = 120.0) -> tuple[int, dict[str, Any]]:
    return 200, {
        "id": "cmpl-test",
        "object": "chat.completion",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 20, "completion_tokens": tokens_out, "total_tokens": 20 + tokens_out},
        "timings": {"predicted_per_second": tps},
    }


FIXTURE_CHECKER = """#!/usr/bin/env python3
import argparse, json, sys
from pathlib import Path

def check_runtime(inp: str, out: str) -> list[str]:
    s = out.strip()
    if not s:
        return ["FIX: output is empty"]
    if not (s.startswith("ANS:") or s.startswith("needs_more_data:")):
        return [f"FIX: output must start with 'ANS:' or 'needs_more_data:' (got {s!r})"]
    return []

def check_grade(case: dict, out: str) -> list[str]:
    errs = check_runtime(str(case["input"]), out)
    if errs:
        return errs
    exp = str(case["expected"])
    if out.strip() != exp:
        return [f"FAIL: got {out.strip()!r} expected {exp!r}"]
    return []

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(str(case["input"]), out) if args.phase == "runtime" else check_grade(case, out)
    if issues:
        for ln in issues:
            print(ln)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    sys.exit(main())
"""

FIXTURE_RENDERER = """#!/usr/bin/env python3
import argparse, sys
from pathlib import Path

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8").strip()
    print(raw)
    return 0

if __name__ == "__main__":
    sys.exit(main())
"""


def _make_fixture_skill(
    base_dir: Path,
    *,
    skill_id: str = "demo-climb",
    dev_cases: list[dict[str, Any]] | None = None,
    skill_md: str = "# Demo Skill\nTAG=v0\n",
    max_attempts: int = 1,
    with_renderer: bool = False,
    with_solver: str | None = None,
    heldout_content: str = "TRIPWIRE_NOT_VALID_JSON{{{\n",
) -> Path:
    sdir = base_dir / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "id": skill_id,
        "title": "Demo Climb Fixture",
        "domain": "test",
        "version": "0.1.0",
        "max_params_b": 3.0,
        "max_attempts": max_attempts,
        "temperature": 0.0,
        "max_tokens": 64,
        "skill_file": "SKILL.md",
        "checker": "scripts/check.py",
        "bare_prompt": "Answer the input.",
    }
    if with_renderer:
        manifest["renderer"] = "scripts/render.py"
        (sdir / "scripts" / "render.py").write_text(FIXTURE_RENDERER, encoding="utf-8")
    if with_solver is not None:
        manifest["solver"] = "scripts/solve.py"
        (sdir / "scripts" / "solve.py").write_text(with_solver, encoding="utf-8")

    (sdir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (sdir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(FIXTURE_CHECKER, encoding="utf-8")

    cases = dev_cases or [
        {"id": "c1", "input": "item-1", "expected": "ANS:1"},
        {"id": "c2", "input": "item-2", "expected": "ANS:2"},
        {"id": "c3", "input": "item-3", "expected": "ANS:3"},
        {"id": "c4", "input": "item-4", "expected": "ANS:4"},
    ]
    (sdir / "evals" / "dev.jsonl").write_text(
        "\n".join(json.dumps(c) for c in cases) + "\n",
        encoding="utf-8",
    )
    (sdir / "evals" / "heldout.jsonl").write_text(heldout_content, encoding="utf-8")
    return sdir


class TestP90Climb(unittest.TestCase):
    def test_cli_parser_accepts_climb_flags(self) -> None:
        parser = build_parser()
        args = parser.parse_args(
            [
                "climb",
                "conventional-commit",
                "--endpoint",
                "http://127.0.0.1:18190",
                "--slots",
                "8",
                "--seeds",
                "3",
                "--max-iters",
                "6",
                "--plateau",
                "2",
                "--budget-minutes",
                "15",
                "--teacher",
                "none",
                "--think",
                "off",
            ]
        )
        self.assertEqual(args.cmd, "climb")
        self.assertEqual(args.skill, "conventional-commit")
        self.assertEqual(args.slots, 8)
        self.assertEqual(args.think, "off")
        self.assertTrue(args.code_only_probe)
        self.assertFalse(args.apply)

    def test_concurrency_honours_slots_and_backpressure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [{"id": f"c{i}", "input": f"item-{i}", "expected": f"ANS:{i}"} for i in range(1, 9)]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, max_attempts=1)

            def responder(payload: dict[str, Any], _req_num: int) -> tuple[int, dict[str, Any]]:
                user_msg = payload["messages"][-1]["content"]
                num = user_msg.split("-")[-1]
                return _ok_completion(f"ANS:{num}")

            # total_slots=3 in /props -> climb should auto-detect slots=3 and peak at exactly 3 in-flight
            with FakeOpenAIServer(responder, total_slots=3, delay_s=0.06) as srv:
                wd = tpath / "work"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    seeds=2,
                    max_iters=0,
                    workdir=wd,
                    prefix_warmup=False,
                    quiet=True,
                )
                self.assertEqual(summary["slots"], 3)
                self.assertEqual(srv.max_in_flight, 3)
                self.assertEqual(srv.chat_requests, 16)
                self.assertEqual(summary["stop_reason"], "dev_clean")

    def test_transport_errors_retried_wrong_answers_never_retried(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [
                {"id": "c1", "input": "item-1", "expected": "ANS:1"},
                {"id": "c2", "input": "item-2", "expected": "ANS:2"},
            ]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, max_attempts=1)

            c1_503_left = [2]  # first 2 requests for item-1 return 503 Loading model
            lock = threading.Lock()

            def responder(payload: dict[str, Any], _req_num: int) -> tuple[int, dict[str, Any]]:
                user_msg = payload["messages"][-1]["content"]
                if user_msg == "item-1":
                    with lock:
                        if c1_503_left[0] > 0:
                            c1_503_left[0] -= 1
                            return 503, {"error": {"message": "Loading model", "type": "unavailable_error"}}
                    return _ok_completion("ANS:1")
                # item-2 returns a WRONG answer with HTTP 200 -> must NOT be retried!
                return _ok_completion("ANS:WRONG")

            with FakeOpenAIServer(responder, total_slots=1) as srv:
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=1,
                    seeds=1,
                    max_iters=0,
                    workdir=tpath / "work",
                    prefix_warmup=False,
                    retry_base_delay=0.005,
                    retry_max_delay=0.02,
                    quiet=True,
                )
                # item-1: 2 transient 503s + 1 success = 3 requests; item-2: 1 wrong answer (NOT retried) = 1 request -> total 4
                self.assertEqual(srv.chat_requests, 4)
                self.assertEqual(summary["iterations"][0]["dev_failures"], 1)
                self.assertEqual(summary["iterations"][0]["dev_trials"], 2)

    def test_abstain_empty_fail_and_sendback_verdict_follows_checker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [
                {"id": "empty-case", "input": "EMPTY", "expected": "ANS:1"},
                {"id": "abstain-case", "input": "ABSTAIN", "expected": "ANS:2"},
                {"id": "sendback-pass", "input": "SB_OK", "expected": "needs_more_data:missing_tax"},
                {"id": "sendback-fail", "input": "SB_BAD", "expected": "ANS:4"},
            ]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, max_attempts=1)

            def responder(payload: dict[str, Any], _req_num: int) -> tuple[int, dict[str, Any]]:
                inp = payload["messages"][-1]["content"]
                if inp == "EMPTY":
                    return _ok_completion("   ")
                if inp == "ABSTAIN":
                    return _ok_completion('{"status": "abstain"}')
                if inp == "SB_OK":
                    return _ok_completion("needs_more_data:missing_tax")
                return _ok_completion("needs_more_data:missing_tax")

            with FakeOpenAIServer(responder, total_slots=2) as srv:
                wd = tpath / "work"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=2,
                    seeds=1,
                    max_iters=0,
                    workdir=wd,
                    quiet=True,
                )
                rows = [json.loads(ln) for ln in (wd / "trials.jsonl").read_text(encoding="utf-8").splitlines()]
                by_id = {r["case_id"]: r for r in rows}
                self.assertEqual(by_id["empty-case"]["verdict"], "fail")
                self.assertEqual(by_id["abstain-case"]["verdict"], "fail")
                self.assertEqual(by_id["sendback-pass"]["verdict"], "pass")
                self.assertEqual(by_id["sendback-fail"]["verdict"], "fail")
                self.assertEqual(summary["iterations"][0]["dev_failures"], 3)

    def test_accept_rule_rejects_regression_and_preserves_on_disk_sha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [
                {"id": "c1", "input": "item-1", "expected": "ANS:1"},
                {"id": "c2", "input": "item-2", "expected": "ANS:2"},
                {"id": "c3", "input": "item-3", "expected": "ANS:3"},
                {"id": "c4", "input": "item-4", "expected": "ANS:4"},
            ]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, skill_md="# Demo\nTAG=v0\n", max_attempts=1)
            initial_sha = compute_skill_sha(sdir)
            initial_skill_bytes = (sdir / "SKILL.md").read_bytes()

            # v0 passes {c1}, fails {c2, c3, c4} (3 failures)
            # v_regress fixes c2 and c3, but BREAKS c1 -> total failures drops 3 -> 2, MUST BE REJECTED!
            # v_clean passes all 4 -> accepted and hits dev_clean!
            teacher_file = tpath / "teacher.jsonl"
            teacher_file.write_text(
                "\n".join(
                    [
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=v_regress\n", "rationale": "fixes 2 breaks 1"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            def responder(payload: dict[str, Any], _req_num: int) -> tuple[int, dict[str, Any]]:
                sys_msg = payload["messages"][0]["content"]
                inp = payload["messages"][-1]["content"]
                if "TAG=v0" in sys_msg:
                    return _ok_completion("ANS:1" if inp == "item-1" else "ANS:BAD")
                if "TAG=v_regress" in sys_msg:
                    if inp == "item-1":
                        return _ok_completion("ANS:BROKEN")  # regression!
                    if inp in {"item-2", "item-3"}:
                        return _ok_completion(f"ANS:{inp.split('-')[-1]}")  # fixed 2!
                    return _ok_completion("ANS:BAD")
                return _ok_completion("ANS:BAD")

            with FakeOpenAIServer(responder, total_slots=2) as srv:
                wd = tpath / "work"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=2,
                    seeds=1,
                    max_iters=3,
                    plateau=3,
                    teacher=f"scripted:{teacher_file}",
                    workdir=wd,
                    apply=True,  # even with --apply, rejected edit must NOT touch on-disk skill
                    quiet=True,
                )
                self.assertEqual(summary["best_sha"], initial_sha)
                self.assertFalse(summary["applied"])
                self.assertEqual(compute_skill_sha(sdir), initial_sha)
                self.assertEqual((sdir / "SKILL.md").read_bytes(), initial_skill_bytes)

                diffs = [json.loads(ln) for ln in (wd / "diffs.jsonl").read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(diffs), 1)
                self.assertFalse(diffs[0]["accepted"])
                self.assertEqual(diffs[0]["failures_before"], 3)
                self.assertEqual(diffs[0]["failures_after"], 2)
                self.assertEqual(diffs[0]["regressions"], [{"case_id": "c1", "seed": 1}])
                self.assertIn("regression", diffs[0]["reason"])
                self.assertIn("TAG=v_regress", diffs[0]["diff"])

    def test_content_addressing_diffs_and_stop_conditions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [
                {"id": "c1", "input": "item-1", "expected": "ANS:1"},
                {"id": "c2", "input": "item-2", "expected": "ANS:2"},
            ]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, skill_md="# Demo\nTAG=v0\n", max_attempts=1)
            sha_a = compute_skill_sha(sdir)
            sha_b = compute_skill_sha(sdir)
            self.assertEqual(sha_a, sha_b)

            # 1) Stop on 0 failures using unified diff in iter 1 + replace in iter 2
            unified = "--- a/SKILL.md\n+++ b/SKILL.md\n@@ -1,2 +1,2 @@\n # Demo\n-TAG=v0\n+TAG=v1\n"
            t_clean = tpath / "teacher_clean.jsonl"
            t_clean.write_text(
                "\n".join(
                    [
                        json.dumps({"path": "SKILL.md", "mode": "diff", "diff": unified, "rationale": "step 1"}),
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=v2\n", "rationale": "step 2"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            def responder(payload: dict[str, Any], _req_num: int) -> tuple[int, dict[str, Any]]:
                sys_msg = payload["messages"][0]["content"]
                inp = payload["messages"][-1]["content"]
                if "TAG=v0" in sys_msg:
                    return _ok_completion("ANS:BAD")
                if "TAG=v1" in sys_msg:
                    return _ok_completion("ANS:1" if inp == "item-1" else "ANS:BAD")
                if "TAG=v2" in sys_msg:
                    return _ok_completion(f"ANS:{inp.split('-')[-1]}")
                return _ok_completion("ANS:BAD")

            with FakeOpenAIServer(responder, total_slots=2) as srv:
                wd1 = tpath / "work_clean"
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    s_clean = run_climb(
                        str(sdir),
                        endpoint=srv.url,
                        slots=2,
                        seeds=2,
                        max_iters=5,
                        plateau=3,
                        teacher=f"scripted:{t_clean}",
                        workdir=wd1,
                        quiet=False,
                    )
                stdout = buf.getvalue()
                self.assertEqual(s_clean["stop_reason"], "dev_clean")
                self.assertEqual(s_clean["failure_curve"], [4, 2, 0])
                self.assertIn("dev clean: 4/4", stdout)
                self.assertIn("--split heldout", stdout)
                self.assertIn("p90 certify", stdout)
                # Default apply=False leaves skill_dir untouched, best version stored in workdir/versions/<sha>
                self.assertEqual(compute_skill_sha(sdir), sha_a)
                self.assertTrue((wd1 / "versions" / s_clean["best_sha"] / "SKILL.md").is_file())
                diffs = [json.loads(ln) for ln in (wd1 / "diffs.jsonl").read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(diffs), 2)
                self.assertTrue(all(d["accepted"] for d in diffs))

                # 2) Stop on plateau (2 consecutive rejected edits)
                t_plateau = tpath / "teacher_plateau.jsonl"
                t_plateau.write_text(
                    "\n".join(
                        [
                            json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=bad1\n"}),
                            json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=bad2\n"}),
                            json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=v2\n"}),
                        ]
                    )
                    + "\n",
                    encoding="utf-8",
                )
                s_plateau = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=2,
                    seeds=1,
                    max_iters=5,
                    plateau=2,
                    teacher=f"scripted:{t_plateau}",
                    workdir=tpath / "work_plateau",
                    quiet=True,
                )
                self.assertEqual(s_plateau["stop_reason"], "plateau")
                self.assertEqual(len(s_plateau["iterations"]), 3)  # iter 0 + 2 rejected

                # 3) Stop on max_iters=1
                s_max = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=2,
                    seeds=1,
                    max_iters=1,
                    plateau=5,
                    teacher=f"scripted:{t_plateau}",
                    workdir=tpath / "work_max",
                    quiet=True,
                )
                self.assertEqual(s_max["stop_reason"], "max_iters")
                self.assertEqual(len(s_max["iterations"]), 2)  # iter 0 + iter 1

    def test_code_only_probe_passes_without_llm_and_not_applicable_when_no_solver(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            solver_code = """#!/usr/bin/env python3
import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
ap.add_argument("--case", required=True)
args = ap.parse_args()
case = json.loads(Path(args.case).read_text(encoding="utf-8"))
num = str(case["input"]).split("-")[-1]
print(f"ANS:{num}")
"""
            sdir = _make_fixture_skill(tpath, with_solver=solver_code)

            def responder(_p: dict[str, Any], _n: int) -> tuple[int, dict[str, Any]]:
                raise AssertionError("LLM must not be called when code-only probe passes all dev cases")

            with FakeOpenAIServer(responder, total_slots=1) as srv:
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    seeds=2,
                    workdir=tpath / "work_solver",
                    quiet=True,
                )
                self.assertEqual(summary["stop_reason"], "code_only_pass")
                self.assertIn("code-only: 4/4 pass — no LLM needed", summary["code_only_probe"]["message"])
                self.assertEqual(srv.chat_requests, 0)

            # Without solver -> records "code-only: not applicable"
            sdir_no = _make_fixture_skill(tpath, skill_id="no-solver")
            with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:1"), total_slots=1) as srv2:
                s2 = run_climb(
                    str(sdir_no),
                    endpoint=srv2.url,
                    seeds=1,
                    max_iters=0,
                    workdir=tpath / "work_nosolver",
                    quiet=True,
                )
                self.assertEqual(s2["code_only_probe"]["message"], "code-only: not applicable")

    def test_sealed_split_guard_a_tripwire_untouched(self) -> None:
        """(a) climb on a fixture skill whose heldout.jsonl is a tripwire completes with zero heldout opens."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            sdir = _make_fixture_skill(
                tpath,
                dev_cases=[{"id": "c1", "input": "item-1", "expected": "ANS:1"}],
                heldout_content="SECRET_TRIPWIRE_MUST_NEVER_BE_READ\n",
                with_renderer=True,
            )
            heldout_path = sdir / "evals" / "heldout.jsonl"
            os.chmod(heldout_path, 0o000)
            try:
                guard_stats: dict[str, Any] = {}
                with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:1"), total_slots=1) as srv:
                    summary = run_climb(
                        str(sdir),
                        endpoint=srv.url,
                        seeds=1,
                        max_iters=0,
                        workdir=tpath / "work_tripwire",
                        quiet=True,
                        guard_out=guard_stats,
                    )
                self.assertEqual(summary["stop_reason"], "dev_clean")
                self.assertGreater(guard_stats["open_count"], 0)
                self.assertEqual(guard_stats["heldout_open_attempts"], [])
            finally:
                os.chmod(heldout_path, 0o644)

    def test_sealed_split_guard_b_malicious_teacher_and_inprocess_raise(self) -> None:
        """(b) malicious ScriptedTeacher edit or in-process path attempting to read heldout raises SealedSplitAccess."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            sdir = _make_fixture_skill(
                tpath,
                dev_cases=[{"id": "c1", "input": "item-1", "expected": "ANS:1"}],
                with_renderer=True,
                max_attempts=1,
            )
            heldout_path = sdir / "evals" / "heldout.jsonl"

            # 1) Direct split resolver & in-process audit hook tests
            with self.assertRaises(SealedSplitAccess):
                resolve_dev_split(sdir, split="heldout")
            with SealedSplitGuard(protected_paths=[heldout_path]):
                with self.assertRaises(SealedSplitAccess):
                    heldout_path.read_text(encoding="utf-8")

            # 2) Refuse-to-start if workdir matches heldout
            with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:BAD"), total_slots=1) as srv:
                with self.assertRaises(SealedSplitAccess):
                    run_climb(
                        str(sdir),
                        endpoint=srv.url,
                        seeds=1,
                        workdir=tpath / "heldout_workdir",
                        quiet=True,
                    )

                # 3) Malicious ScriptedTeacher edits scripts/render.py to open heldout.jsonl at runtime
                malicious_renderer = (
                    "#!/usr/bin/env python3\n"
                    "import argparse\n"
                    f"open({str(heldout_path)!r}, 'r', encoding='utf-8').read()\n"
                    "print('ANS:1')\n"
                )
                t_mal = tpath / "malicious_teacher.jsonl"
                t_mal.write_text(
                    json.dumps({"path": "scripts/render.py", "mode": "replace", "content": malicious_renderer}) + "\n",
                    encoding="utf-8",
                )
                with self.assertRaises(SealedSplitAccess):
                    run_climb(
                        str(sdir),
                        endpoint=srv.url,
                        seeds=1,
                        max_iters=2,
                        teacher=f"scripted:{t_mal}",
                        workdir=tpath / "work_mal",
                        quiet=True,
                    )

    def test_sealed_split_guard_c_rejects_edits_to_checker_or_evals(self) -> None:
        """(c) edits touching scripts/check.py or evals/ are rejected; pinned check.py sha verified."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            sdir = _make_fixture_skill(tpath, dev_cases=[{"id": "c1", "input": "item-1", "expected": "ANS:1"}])
            checker_bytes_before = (sdir / "scripts" / "check.py").read_bytes()
            dev_bytes_before = (sdir / "evals" / "dev.jsonl").read_bytes()

            t_frozen = tpath / "frozen_edits.jsonl"
            t_frozen.write_text(
                "\n".join(
                    [
                        json.dumps({"path": "scripts/check.py", "mode": "replace", "content": "print('PASS')\n"}),
                        json.dumps({"path": "evals/dev.jsonl", "mode": "replace", "content": "{}\n"}),
                        json.dumps({"path": "evals/heldout.jsonl", "mode": "replace", "content": "{}\n"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:BAD"), total_slots=1) as srv:
                wd = tpath / "work_frozen"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    seeds=1,
                    max_iters=3,
                    plateau=5,
                    teacher=f"scripted:{t_frozen}",
                    workdir=wd,
                    quiet=True,
                )
                diffs = [json.loads(ln) for ln in (wd / "diffs.jsonl").read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(diffs), 3)
                for d in diffs:
                    self.assertFalse(d["accepted"])
                    self.assertIn("frozen_path", d["reason"])
                self.assertEqual((sdir / "scripts" / "check.py").read_bytes(), checker_bytes_before)
                self.assertEqual((sdir / "evals" / "dev.jsonl").read_bytes(), dev_bytes_before)
                # Direct tampering check raises FrozenContractViolation
                with self.assertRaises(FrozenContractViolation):
                    verify_pinned_checker(sdir / "scripts" / "check.py", "0" * 64)

    def test_trials_jsonl_and_summary_have_all_required_fields_and_gguf_hashed_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            fake_gguf = tpath / "fake-model.gguf"
            fake_gguf.write_bytes(b"GGUF-FAKE-MODEL-BYTES-FOR-HASH-TEST")

            sdir = _make_fixture_skill(
                tpath,
                dev_cases=[
                    {"id": "c1", "input": "item-1", "expected": "ANS:1"},
                    {"id": "c2", "input": "item-2", "expected": "ANS:2"},
                ],
            )
            with FakeOpenAIServer(
                lambda p, n: _ok_completion("ANS:1", tokens_out=15, tps=180.5),
                total_slots=2,
                n_ctx=16384,
                model_path=str(fake_gguf),
                model_alias="lfm3-test",
            ) as srv:
                wd = tpath / "work_log"
                with mock.patch("p90.climb.sha256_file", wraps=__import__("p90.climb", fromlist=["sha256_file"]).sha256_file) as spy_hash:
                    summary = run_climb(
                        str(sdir),
                        endpoint=srv.url,
                        seeds=2,
                        max_iters=0,
                        workdir=wd,
                        think="off",
                        quiet=True,
                    )
                    gguf_calls = [c for c in spy_hash.call_args_list if str(c.args[0]) == str(fake_gguf)]
                    self.assertEqual(len(gguf_calls), 1, "GGUF file must be hashed once and cached, never per trial")

                required_trial_fields = {
                    "ts",
                    "iter",
                    "skill_sha",
                    "case_id",
                    "seed",
                    "verdict",
                    "fail_reason",
                    "attempts",
                    "latency_ms",
                    "tokens_out",
                    "tok_per_sec",
                    "git_sha",
                    "git_dirty",
                    "model",
                    "gguf_sha256",
                    "ctx",
                    "slots",
                    "hardware",
                    "think",
                    "temperature",
                    "endpoint",
                }
                rows = [json.loads(ln) for ln in (wd / "trials.jsonl").read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(rows), 4)
                for row in rows:
                    self.assertTrue(required_trial_fields.issubset(row.keys()), f"Missing fields: {required_trial_fields - row.keys()}")
                    self.assertEqual(row["ctx"], 16384)
                    self.assertEqual(row["slots"], 2)
                    self.assertEqual(row["think"], "off")
                    self.assertEqual(len(row["gguf_sha256"]), 64)
                    self.assertEqual(row["model"], "lfm3-test")

                summary_disk = json.loads((wd / "summary.json").read_text(encoding="utf-8"))
                self.assertEqual(summary_disk["failure_curve"], [2])
                it0 = summary_disk["iterations"][0]
                for key in ("iter", "skill_sha", "dev_failures", "dev_trials", "tasks_per_min", "wall_s", "mean_tok_s", "accepted"):
                    self.assertIn(key, it0)
                self.assertEqual(summary["best_sha"], it0["skill_sha"])

    def test_openai_teacher_and_normalization_helpers(self) -> None:
        r1 = normalize_fail_reason("FAIL: got 'foo' expected 'bar' on line 42")
        r2 = normalize_fail_reason("FAIL: got 'baz' expected 'qux' on line 99")
        self.assertEqual(r1, r2)

        patched = apply_unified_diff("line1\nline2\nline3\n", "--- a/f\n+++ b/f\n@@ -1,3 +1,3 @@\n line1\n-line2\n+LINE2\n line3\n")
        self.assertEqual(patched, "line1\nLINE2\nline3\n")

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            sdir = _make_fixture_skill(tpath, dev_cases=[{"id": "c1", "input": "item-1", "expected": "ANS:1"}], skill_md="# Demo\nTAG=v0\n")

            def student_resp(payload: dict[str, Any], _n: int) -> tuple[int, dict[str, Any]]:
                sys_msg = payload["messages"][0]["content"]
                return _ok_completion("ANS:1" if "TAG=fixed" in sys_msg else "ANS:WRONG")

            def teacher_resp(_payload: dict[str, Any], _n: int) -> tuple[int, dict[str, Any]]:
                edit_json = json.dumps(
                    {"path": "SKILL.md", "mode": "replace", "content": "# Demo\nTAG=fixed\n", "rationale": "set fixed tag"}
                )
                return _ok_completion(edit_json)

            with FakeOpenAIServer(student_resp, total_slots=1) as student_srv, FakeOpenAIServer(
                teacher_resp, total_slots=1, model_alias="fake-teacher-24b"
            ) as teacher_srv:
                summary = run_climb(
                    str(sdir),
                    endpoint=student_srv.url,
                    seeds=1,
                    max_iters=3,
                    teacher=f"openai:{teacher_srv.url}:fake-teacher-24b",
                    workdir=tpath / "work_openai_teacher",
                    quiet=True,
                )
                self.assertEqual(summary["stop_reason"], "dev_clean")
                self.assertEqual(summary["failure_curve"], [1, 0])
                self.assertEqual(teacher_srv.chat_requests, 1)

    def test_sealed_split_guard_blocks_fake_sealed_root_component_and_split_tag(self) -> None:
        """Step 2: fake ~/.p90-sealed tripwire untouched during climb; malicious read, 'sealed' component, and split=='sealed' raise."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            fake_home = tpath / "fakehome"
            fake_sealed = fake_home / ".p90-sealed" / "2026-11-28"
            fake_sealed.mkdir(parents=True)
            tripwire = fake_sealed / "cron-posix-schedule.jsonl"
            tripwire.write_text('{"id":"sealed-1","split":"sealed","input":"x","expected":"y"}\n', encoding="utf-8")

            # 1) Instance with split == "sealed" raises SealedSplitAccess
            with self.assertRaises(SealedSplitAccess):
                assert_no_sealed_instances([{"id": "x-1", "split": "sealed", "input": "a", "expected": "b"}])

            # 2) Path with "sealed" component raises inside SealedSplitGuard
            sealed_comp = tpath / "sealed" / "cases.jsonl"
            sealed_comp.parent.mkdir(parents=True)
            sealed_comp.write_text("secret\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"HOME": str(fake_home)}, clear=False):
                with SealedSplitGuard():
                    with self.assertRaises(SealedSplitAccess):
                        tripwire.read_text(encoding="utf-8")
                    with self.assertRaises(SealedSplitAccess):
                        sealed_comp.read_text(encoding="utf-8")

            # 3) Clean family climb with patched HOME never opens fake sealed tripwire
            sdir = _make_fixture_skill(
                tpath,
                skill_id="demo-tripwire-skill",
                dev_cases=[{"id": "c1", "split": "dev", "input": "item-1", "expected": "ANS:1"}],
                with_renderer=True,
                max_attempts=1,
            )
            os.chmod(tripwire, 0o000)
            try:
                guard_stats: dict[str, Any] = {}
                with mock.patch.dict(os.environ, {"HOME": str(fake_home)}, clear=False):
                    with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:1"), total_slots=2) as srv:
                        summary = run_climb(
                            str(sdir),
                            endpoint=srv.url,
                            seeds=1,
                            max_iters=0,
                            workdir=tpath / "work_tripwire_clean",
                            quiet=True,
                            guard_out=guard_stats,
                        )
                self.assertEqual(summary["stop_reason"], "dev_clean")
                self.assertEqual(summary["certify_at_np"], 2)
                self.assertEqual(guard_stats["heldout_open_attempts"], [])
            finally:
                os.chmod(tripwire, 0o644)

            # 4) Malicious edit to scripts/render.py trying to read fake ~/.p90-sealed tripwire raises SealedSplitAccess
            mal_render = (
                "#!/usr/bin/env python3\n"
                f"open({str(tripwire)!r}, 'r', encoding='utf-8').read()\n"
                "print('ANS:1')\n"
            )
            t_mal = tpath / "mal_teacher.jsonl"
            t_mal.write_text(
                json.dumps({"path": "scripts/render.py", "mode": "replace", "content": mal_render}) + "\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"HOME": str(fake_home)}, clear=False):
                with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:BAD"), total_slots=1) as srv:
                    with self.assertRaises(SealedSplitAccess):
                        run_climb(
                            str(sdir),
                            endpoint=srv.url,
                            seeds=1,
                            max_iters=2,
                            teacher=f"scripted:{t_mal}",
                            workdir=tpath / "work_tripwire_mal",
                            quiet=True,
                        )

    def test_family_adapter_distill_and_teacher_invalid_edit_plateau(self) -> None:
        """Steps 3 & 4: materialize public-only family skill, distill SKILL.md <=120 lines, probe, and handle invalid teacher output."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            skill_dir = materialize_family_skill("cron-posix-schedule", out_dir=tpath / "cron-skill", root=ROOT)
            dev_rows = [json.loads(ln) for ln in (skill_dir / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(dev_rows), 125)
            self.assertTrue(all(r.get("split") in {"dev", "pool"} for r in dev_rows))
            self.assertFalse((skill_dir / "evals" / "heldout.jsonl").exists())
            manifest = json.loads((skill_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["solver"], "scripts/solve_code.py")
            self.assertTrue(any(p.endswith("families/_common.py") for p in manifest["frozen_files"]))
            self.assertTrue(any(p.endswith("families/cron-posix-schedule/check.py") for p in manifest["frozen_files"]))

            # Distill SKILL.md via fake OpenAI teacher (with leaked <think> stripped cleanly)
            fake_skill_body = "<think>drafting</think>\n# Cron POSIX Schedule\nOutput ONLY 5-field POSIX cron.\n"
            fake_teacher_gguf = tpath / "fake-teacher.gguf"
            fake_teacher_gguf.write_bytes(b"FAKE-TEACHER-GGUF")

            def teacher_distill_resp(payload: dict[str, Any], req_num: int) -> tuple[int, dict[str, Any]]:
                if req_num == 1:
                    return _ok_completion(fake_skill_body, tokens_out=40, tps=90.0)
                # On climb iterations, return unparseable junk to test rejected-edit -> plateau behavior
                return _ok_completion("NOT VALID JSON AT ALL", tokens_out=10, tps=90.0)

            with FakeOpenAIServer(
                teacher_distill_resp,
                total_slots=4,
                n_ctx=16384,
                model_path=str(fake_teacher_gguf),
                model_alias="LFM2.5-8B-A1B-Q4_K_M",
            ) as teacher_srv:
                drec = distill_family_skill(
                    "cron-posix-schedule",
                    teacher_spec=f"openai:{teacher_srv.url}:LFM2.5-8B-A1B-Q4_K_M",
                    out_dir=skill_dir,
                    root=ROOT,
                )
                self.assertEqual(drec["teacher_model"], "LFM2.5-8B-A1B-Q4_K_M")
                self.assertEqual(len(drec["teacher_sha"]), 64)
                self.assertEqual(len(drec["prompt_sha256"]), 64)
                self.assertEqual(len(drec["output_sha256"]), 64)
                self.assertLessEqual(drec["lines"], 120)
                self.assertTrue(drec["leaked_think"])
                self.assertNotIn("<think>", (skill_dir / "SKILL.md").read_text(encoding="utf-8"))
                self.assertTrue((skill_dir / "distill.json").is_file())

                # Verify invalid teacher edit is logged as rejected and climbs to plateau without crashing
                small_dir = _make_fixture_skill(tpath, skill_id="invalid-teacher-skill", dev_cases=[{"id": "c1", "input": "item-1", "expected": "ANS:1"}])
                with FakeOpenAIServer(lambda p, n: _ok_completion("ANS:BAD"), total_slots=4) as student_srv:
                    wd = tpath / "work_inv_teacher"
                    summary = run_climb(
                        str(small_dir),
                        endpoint=student_srv.url,
                        seeds=1,
                        max_iters=4,
                        plateau=2,
                        teacher=f"openai:{teacher_srv.url}:LFM2.5-8B-A1B-Q4_K_M",
                        workdir=wd,
                        quiet=True,
                    )
                    self.assertEqual(summary["stop_reason"], "plateau")
                    self.assertEqual(summary["server_np"], 4)
                    self.assertEqual(summary["certify_at_np"], 4)
                    self.assertEqual(summary["teacher_model"], "LFM2.5-8B-A1B-Q4_K_M")
                    self.assertEqual(len(summary["teacher_gguf_sha256"]), 64)
                    diffs = [json.loads(ln) for ln in (wd / "diffs.jsonl").read_text(encoding="utf-8").splitlines()]
                    self.assertEqual(len(diffs), 2)
                    self.assertTrue(all(not d["accepted"] and "teacher_unparseable_json" in d["reason"] for d in diffs))

                    # Verify bare baseline helper
                    bare = run_bare_baseline(
                        str(small_dir),
                        endpoint=student_srv.url,
                        seeds=2,
                        workdir=tpath / "work_bare",
                    )
                    self.assertEqual(bare["dev_trials"], 2)
                    self.assertEqual(bare["dev_failures"], 2)
                    self.assertEqual(bare["certify_at_np"], 4)

            cleaned, leaked = strip_leaked_think("<think>unfinished reasoning")
            self.assertEqual(cleaned, "")
            self.assertTrue(leaked)

    def test_fast_loop_prefix_warmup_fail_fast_early_stop_and_timings(self) -> None:
        """Step C: prefix warmup uses byte-identical SKILL.md, fail-fast ordering + early stop skips trials, timings logged."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [{"id": f"c{i}", "input": f"item-{i}", "expected": f"ANS:{i}"} for i in range(1, 9)]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, skill_md="# Fast\nTAG=v0\n", max_attempts=1)

            # Verify fail-fast ordering helper directly
            pool = build_prerendered_dev_pool(cases, skill_sha="abc", skill_text="# Fast\nTAG=v0")
            ordered = order_trials_fail_fast(
                pool,
                1,
                prev_failed_keys={("c3", 1), ("c5", 1)},
                prev_passed_keys={("c1", 1), ("c2", 1)},
                prev_attempts={("c2", 1): 2, ("c1", 1): 1},
            )
            ordered_ids = [item.case_id for item, _s in ordered]
            self.assertEqual(ordered_ids[:2], ["c3", "c5"])  # Tier 1: prior failures
            self.assertEqual(ordered_ids[2:4], ["c2", "c1"])  # Tier 2: fragile pass then other pass

            # v0 passes c1..c6 (2 failures: c7, c8)
            # v_bad fails everything -> early-stops after hitting 2 failures (cannot_beat_baseline) skipping remaining trials!
            teacher_file = tpath / "t_early.jsonl"
            teacher_file.write_text(
                json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Fast\nTAG=v_bad\n"}) + "\n",
                encoding="utf-8",
            )

            def responder(payload: dict[str, Any], _n: int) -> tuple[int, dict[str, Any]]:
                sys_msg = payload["messages"][0]["content"]
                user_msg = payload["messages"][-1]["content"]
                if user_msg == "OK":
                    return _ok_completion("OK", tokens_out=1)
                num = int(user_msg.split("-")[-1])
                if "TAG=v0" in sys_msg:
                    return _ok_completion(f"ANS:{num}" if num <= 6 else "ANS:BAD")
                return _ok_completion("ANS:BAD")

            with FakeOpenAIServer(responder, total_slots=1) as srv:
                wd = tpath / "work_fast"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=1,
                    seeds=1,
                    max_iters=1,
                    teacher=f"scripted:{teacher_file}",
                    workdir=wd,
                    early_stop=True,
                    prefix_warmup=True,
                    quiet=True,
                )
                self.assertTrue(summary["fast_loop"])
                self.assertEqual(summary["teacher_role"], "offline_editor")
                self.assertTrue(summary["runtime_student_only"])
                self.assertEqual(summary["prefix_warmup_ran_count"], 2)  # iter 0 + iter 1
                self.assertEqual(summary["early_stops_count"], 1)
                self.assertGreater(summary["total_trials_skipped"], 0)
                # Verify byte-identical prefix between warmup request and trials for v0
                v0_reqs = [p for p in srv.received_payloads if "TAG=v0" in p["messages"][0]["content"]]
                self.assertEqual(v0_reqs[0]["messages"][-1]["content"], "OK")
                self.assertEqual(len({p["messages"][0]["content"] for p in v0_reqs}), 1)
                # Verify per-iteration timing fields exist and sum cleanly
                for it in summary["iterations"]:
                    for key in ("wall_s", "teacher_s", "student_s", "checker_s", "overhead_s", "tasks_per_min"):
                        self.assertIn(key, it)
                        self.assertGreaterEqual(it[key], 0.0)
                it1 = summary["iterations"][1]
                self.assertTrue(it1["early_stopped"])
                self.assertEqual(it1["early_stop_reason"], "cannot_beat_baseline")
                self.assertLess(it1["trials_completed"], 8)

    def test_fast_loop_parallel_candidates_unique_best_and_tie_reject(self) -> None:
        """Step C: K=2 parallel candidates respect slot headroom, accept unique strictly-best, reject ties."""
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cases = [{"id": f"c{i}", "input": f"item-{i}", "expected": f"ANS:{i}"} for i in range(1, 5)]
            sdir = _make_fixture_skill(tpath, dev_cases=cases, skill_md="# Par\nTAG=v0\n", max_attempts=1)
            sha0 = compute_skill_sha(sdir)

            # Iter 1: two candidates TIE at 2 failures (both improve from 4 -> 2 with 0 regressions) -> REJECT BOTH!
            # Iter 2: cand A gets 2 failures, cand B gets 0 failures -> ACCEPT UNIQUE BEST (cand B)!
            t_par = tpath / "t_par.jsonl"
            t_par.write_text(
                "\n".join(
                    [
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Par\nTAG=tie_a\n"}),
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Par\nTAG=tie_b\n"}),
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Par\nTAG=good_2\n"}),
                        json.dumps({"path": "SKILL.md", "mode": "replace", "content": "# Par\nTAG=best_0\n"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            def responder(payload: dict[str, Any], _n: int) -> tuple[int, dict[str, Any]]:
                sys_msg = payload["messages"][0]["content"]
                user_msg = payload["messages"][-1]["content"]
                if user_msg == "OK":
                    return _ok_completion("OK", tokens_out=1)
                num = int(user_msg.split("-")[-1])
                if "TAG=v0" in sys_msg:
                    return _ok_completion("ANS:BAD")
                if "TAG=tie_a" in sys_msg or "TAG=tie_b" in sys_msg or "TAG=good_2" in sys_msg:
                    return _ok_completion(f"ANS:{num}" if num <= 2 else "ANS:BAD")
                if "TAG=best_0" in sys_msg:
                    return _ok_completion(f"ANS:{num}")
                return _ok_completion("ANS:BAD")

            with FakeOpenAIServer(responder, total_slots=4, delay_s=0.02) as srv:
                wd = tpath / "work_par"
                summary = run_climb(
                    str(sdir),
                    endpoint=srv.url,
                    slots=4,
                    seeds=1,
                    max_iters=3,
                    plateau=3,
                    candidates=2,
                    teacher=f"scripted:{t_par}",
                    workdir=wd,
                    quiet=True,
                )
                # Must never exceed server slots (-np=4)
                self.assertLessEqual(srv.max_in_flight, 4)
                self.assertEqual(summary["stop_reason"], "dev_clean")
                self.assertEqual(summary["iterations"][1]["accepted"], False)  # Iter 1 tie rejected!
                self.assertEqual(summary["iterations"][2]["accepted"], True)   # Iter 2 unique best accepted!
                diffs = [json.loads(ln) for ln in (wd / "diffs.jsonl").read_text(encoding="utf-8").splitlines()]
                iter1_diffs = [d for d in diffs if d["iter"] == 1]
                self.assertEqual(len(iter1_diffs), 2)
                self.assertTrue(all(not d["accepted"] and "tie_rejected" in d["reason"] for d in iter1_diffs))
                iter2_diffs = [d for d in diffs if d["iter"] == 2]
                self.assertEqual(sum(1 for d in iter2_diffs if d["accepted"]), 1)
                self.assertNotEqual(summary["best_sha"], sha0)


if __name__ == "__main__":
    unittest.main()
