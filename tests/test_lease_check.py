"""Tests for scripts/lease_check.py against a local fake hub (no real network)."""
from __future__ import annotations

import http.server
import importlib.util
import json
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "lease_check.py"
CI_YML = ROOT / ".github" / "workflows" / "ci.yml"

_spec = importlib.util.spec_from_file_location("lease_check", SCRIPT)
lease_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lease_check)

FAST = {"timeout": 0.3, "backoff": 0.01}


def iso(hours_from_now: float) -> str:
    when = datetime.now(timezone.utc) + timedelta(hours=hours_from_now)
    return when.isoformat(timespec="milliseconds").replace("+00:00", "Z")


OPENED_AT = iso(-1)  # the PR was opened an hour ago


def lease_view(lease_id: str, login: str = "alice", active: bool = True, expires_utc: str | None = None) -> dict:
    return {"lease_id": lease_id, "unit_id": "u1", "login": login,
            "expires_utc": expires_utc or iso(24), "active": active}


def commit(subject: str, body: str = "", trailers: str = "") -> str:
    parts = [subject] + [p for p in (body, trailers) if p]
    return "\n\n".join(parts) + "\n" + lease_check.COMMIT_SEP


class FakeHub:
    """Serves GET /p90/api/desk/lease/<id>. Each request takes the next scripted reply.

    A reply is (status, body) or ("sleep", seconds, status, body). The last reply repeats.
    """

    def __init__(self, *replies) -> None:
        self.replies = list(replies)
        self.paths: list[str] = []
        hub = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                hub.paths.append(self.path)
                reply = hub.replies[min(len(hub.paths), len(hub.replies)) - 1]
                if reply[0] == "sleep":
                    time.sleep(reply[1])
                    reply = reply[2:]
                status, body = reply
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                except OSError:
                    pass

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.httpd.block_on_close = False
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/p90/api"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def __enter__(self) -> FakeHub:
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class RawHub:
    """A socket server that answers every connection with the same raw bytes, then closes."""

    def __init__(self, reply: bytes) -> None:
        self.reply = reply
        self.hits = 0
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}/p90/api"
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        while not self.stop.is_set():
            try:
                conn, _ = self.sock.accept()
            except OSError:
                continue
            with conn:
                self.hits += 1
                try:
                    conn.settimeout(1)
                    conn.recv(4096)
                    conn.sendall(self.reply)
                except OSError:
                    pass

    def __enter__(self) -> RawHub:
        return self

    def __exit__(self, *exc) -> None:
        self.stop.set()
        self.thread.join(2)
        self.sock.close()


def dead_url() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return f"http://127.0.0.1:{port}/p90/api"


class LeaseCheckCases(unittest.TestCase):
    def run_check(self, author: str, commits: str, hub: str, opened_at: str | None = OPENED_AT) -> tuple[int, str]:
        return lease_check.check(author, commits, opened_at, hub, **FAST)

    def test_case01_no_trailer_passes_without_network(self) -> None:
        commits = commit("feat: add skill", "Plain body.", "Co-Authored-By: A <a@example.com>")
        code, msg = self.run_check("alice", commits, dead_url())
        self.assertEqual((code, msg), (0, "no lease claimed"))

    def test_case02_active_lease_held_by_author_passes(self) -> None:
        with FakeHub((200, lease_view("l-abc"))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", "Body.", "Lease: l-abc"), hub.url)
        self.assertEqual(code, 0, msg)
        self.assertEqual(hub.paths, ["/p90/api/desk/lease/l-abc"])

    def test_case03_holder_differs_from_author_fails(self) -> None:
        with FakeHub((200, lease_view("l-abc", login="bob"))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual(code, 1)
        self.assertIn("lease is held by another account", msg)
        self.assertIn("bob", msg)
        self.assertIn("alice", msg)

    def test_case04_holder_login_compare_ignores_case(self) -> None:
        with FakeHub((200, lease_view("l-abc", login="Alice"))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="lease: l-abc"), hub.url)
        self.assertEqual(code, 0, msg)
        self.assertEqual(hub.paths, ["/p90/api/desk/lease/l-abc"])

    def test_case05_lease_expired_before_the_pr_opened_fails(self) -> None:
        for expires in (iso(-2), OPENED_AT):
            with self.subTest(expires=expires), FakeHub((200, lease_view("l-abc", active=False, expires_utc=expires))) as hub:
                code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
                self.assertEqual(code, 1)
                self.assertIn("lease expired", msg)

    def test_case05b_lease_that_expired_after_the_pr_opened_passes(self) -> None:
        with FakeHub((200, lease_view("l-abc", active=False, expires_utc=iso(-0.5)))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual(code, 0, msg)

    def test_case05c_lease_released_early_fails(self) -> None:
        with FakeHub((200, lease_view("l-abc", active=False, expires_utc=iso(24)))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual(code, 1)
        self.assertIn("lease released", msg)

    def test_case05d_expired_lease_held_by_another_account_still_fails(self) -> None:
        with FakeHub((200, lease_view("l-abc", login="bob", active=False, expires_utc=iso(-0.5)))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual(code, 1)
        self.assertIn("lease is held by another account", msg)

    def test_case05e_missing_or_bad_opened_at_fails_with_no_request(self) -> None:
        for opened_at in (None, "", "yesterday", "2026-11-30T10:00:00"):
            with self.subTest(opened_at=opened_at), FakeHub((200, lease_view("l-abc"))) as hub:
                code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url, opened_at)
                self.assertEqual(code, 1)
                self.assertIn("--opened-at", msg)
                self.assertEqual(hub.paths, [])

    def test_case06_unknown_lease_fails_not_found(self) -> None:
        with FakeHub((404, {"error": "lease not found"})) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-missing"), hub.url)
        self.assertEqual(code, 1)
        self.assertIn("lease not found", msg)
        self.assertEqual(len(hub.paths), 1)

    def test_case07_two_lease_ids_fail_before_network(self) -> None:
        commits = commit("feat: a", trailers="Lease: l-one") + commit("feat: b", trailers="Lease: l-two")
        with FakeHub((200, lease_view("l-one"))) as hub:
            code, msg = self.run_check("alice", commits, hub.url)
        self.assertEqual(code, 1)
        self.assertIn("one lease per PR", msg)
        self.assertEqual(hub.paths, [])

    def test_case07b_same_lease_on_every_commit_is_one_lease(self) -> None:
        commits = commit("feat: a", trailers="Lease: l-one") + commit("feat: b", trailers="Lease: l-one")
        with FakeHub((200, lease_view("l-one"))) as hub:
            code, msg = self.run_check("alice", commits, hub.url)
        self.assertEqual(code, 0, msg)

    def test_case08_invalid_id_fails_with_no_request(self) -> None:
        with FakeHub((200, lease_view("x"))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: ../x"), hub.url)
        self.assertEqual(code, 1)
        self.assertIn("invalid lease id", msg)
        self.assertNotIn("../x", msg)
        self.assertEqual(hub.paths, [])

    def test_case09_hub_times_out_twice_then_answers(self) -> None:
        slow = ("sleep", 0.8, 200, lease_view("l-abc"))
        with FakeHub(slow, slow, (200, lease_view("l-abc"))) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual(code, 0, msg)
        self.assertEqual(len(hub.paths), 3)

    def test_case10_hub_down_fails_closed(self) -> None:
        code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), dead_url())
        self.assertEqual((code, msg), (2, "hub unavailable; re-run the job"))

    def test_case10b_server_error_retries_then_fails_closed(self) -> None:
        with FakeHub((503, {"error": "down"})) as hub:
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
        self.assertEqual((code, msg), (2, "hub unavailable; re-run the job"))
        self.assertEqual(len(hub.paths), 3)

    def test_case10c_non_json_or_wrong_shape_fails_closed(self) -> None:
        bad_expiry = {**lease_view("l-abc"), "expires_utc": "soon"}
        for body in (b"<html>oops</html>", {"lease_id": "l-abc"}, lease_view("l-other"), bad_expiry):
            with self.subTest(body=body), FakeHub((200, body)) as hub:
                code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
                self.assertEqual((code, msg), (2, "hub unavailable; re-run the job"))

    def test_case10d_bad_status_line_or_truncated_body_retries_then_fails_closed(self) -> None:
        replies = {
            "bad status line": b"garbage\r\n\r\n",
            "truncated body": b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n{\"lease_id\":",
        }
        for name, reply in replies.items():
            with self.subTest(name), RawHub(reply) as hub:
                code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), hub.url)
                self.assertEqual((code, msg), (2, "hub unavailable; re-run the job"))
                self.assertEqual(hub.hits, 3)

    def test_case11_lease_line_in_body_is_not_a_trailer(self) -> None:
        cases = [
            commit("feat: x", "Lease: l-abc", "Co-Authored-By: A <a@example.com>"),
            commit("feat: x", "Lease: l-abc\nSome prose after it.", "Co-Authored-By: A <a@example.com>"),
            commit("feat: x", trailers="Lease: l-abc\nnot a trailer line"),
            commit("Lease: l-abc"),
        ]
        for commits in cases:
            with self.subTest(commits=commits):
                self.assertEqual(self.run_check("alice", commits, dead_url()), (0, "no lease claimed"))

    def test_case11c_lease_ids_match_what_git_reports(self) -> None:
        cases = {
            "signed-off-by then prose": ("feat: x\n\nBody.\n\nSigned-off-by: A <a@x>\nLease: l-abc\nsome prose\n", ["l-abc"]),
            "cherry-pick note": ("feat: x\n\nBody.\n\nLease: l-abc\n(cherry picked from commit " + "a" * 40 + ")\n", ["l-abc"]),
            "folded continuation": ("feat: x\n\nBody.\n\nLease: l-abc\n  l-def\n", ["l-abc l-def"]),
            "patch divider is prose": ("feat: x\n\nLease: l-top\n---\nmore\n\nSigned-off-by: A <a@x>\n", []),
        }
        for name, (msg, expected) in cases.items():
            with self.subTest(name):
                parsed = subprocess.run(["git", "interpret-trailers", "--parse", "--no-divider"], input=msg,
                                        capture_output=True, text=True, check=True).stdout
                from_git = [line.split(":", 1)[1].strip() for line in parsed.splitlines()
                            if line.split(":", 1)[0].strip().lower() == "lease"]
                self.assertEqual(from_git, expected)
                self.assertEqual(lease_check.lease_ids(msg + lease_check.COMMIT_SEP), expected)

    def test_case11d_folded_lease_value_is_an_invalid_id(self) -> None:
        commits = commit("feat: x", "Body.", "Lease: l-abc\n  l-def")
        code, msg = self.run_check("alice", commits, dead_url())
        self.assertEqual(code, 1)
        self.assertIn("invalid lease id", msg)

    def test_case11e_git_failure_fails_closed(self) -> None:
        with mock.patch.object(lease_check.subprocess, "run", side_effect=FileNotFoundError("git")):
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), dead_url())
        self.assertEqual((code, msg), (2, "git interpret-trailers failed; re-run the job"))

    def test_case11f_workflow_git_log_keeps_subject_rule_for_older_commits(self) -> None:
        """An older commit whose subject paragraph holds `Lease:` is no trailer, as git reads it."""
        line = re.search(r"^\s*(git log .*?) > ", _job_block(CI_YML.read_text(encoding="utf-8"), "lease-check"), re.M).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "PATH": "/usr/bin:/bin",
                   "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com",
                   "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com"}
            def git(*args: str) -> str:
                return subprocess.run(["git", *args], cwd=tmp, env=env, check=True,
                                      capture_output=True, text=True).stdout
            git("init", "-q")
            git("commit", "-q", "--allow-empty", "-m", "base")
            base = git("rev-parse", "HEAD").strip()
            git("commit", "-q", "--allow-empty", "-m", "chore: tidy\nLease: l-other\n")
            git("commit", "-q", "--allow-empty", "-m", "feat: x\n\nBody.\n\nLease: l-abc\n")
            head = git("rev-parse", "HEAD").strip()
            out = subprocess.run(["bash", "-c", line], cwd=tmp, check=True, capture_output=True,
                                 env={**env, "BASE_SHA": base, "HEAD_SHA": head}).stdout.decode()
        self.assertEqual(lease_check.lease_ids(out), ["l-abc"])

    def test_case11g_git_nonzero_exit_fails_closed(self) -> None:
        real_run = subprocess.run
        def bad_flag(argv, **kw):
            return real_run(["git", "interpret-trailers", "--no-such-flag"], **kw)
        with mock.patch.object(lease_check.subprocess, "run", side_effect=bad_flag):
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), dead_url())
        self.assertEqual((code, msg), (2, "git interpret-trailers failed; re-run the job"))

    def test_case11h_git_timeout_fails_closed(self) -> None:
        with mock.patch.object(lease_check.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired(["git"], 30)):
            code, msg = self.run_check("alice", commit("feat: x", trailers="Lease: l-abc"), dead_url())
        self.assertEqual((code, msg), (2, "git interpret-trailers failed; re-run the job"))

    def test_case11i_global_git_config_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "gitconfig"
            # With this config git would not see `Lease:` as a trailer, and the check would pass open.
            cfg.write_text('[trailer]\n\tseparators = "%"\n', encoding="utf-8")
            with mock.patch.dict(lease_check.os.environ, {"GIT_CONFIG_GLOBAL": str(cfg)}):
                code, msg = self.run_check("alice", commit("feat: x", "Body.", "Lease: l-abc"), dead_url())
        self.assertEqual((code, msg), (2, "hub unavailable; re-run the job"))

    def test_case11b_lease_among_other_trailers_is_found(self) -> None:
        msg = "feat: x\n\nBody.\n\nSigned-off-by: A <a@example.com>\nLease:  l-abc \nCo-Authored-By: B <b@example.com>\n"
        self.assertEqual(lease_check.lease_ids(msg), ["l-abc"])

    def test_rule09_cli_output_never_echoes_commit_text(self) -> None:
        secret = "ghp_" + "A" * 36
        commits = commit("feat: x", f"token {secret} in the body", "Lease: l-abc")
        with FakeHub((200, lease_view("l-abc", login="bob"))) as hub, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "commits.txt"
            path.write_text(commits, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--author", "alice", "--commits-file", str(path),
                 "--opened-at", OPENED_AT, "--hub", hub.url],
                capture_output=True, text=True, timeout=60,
            )
        self.assertEqual(proc.returncode, 1)
        out = proc.stdout + proc.stderr
        self.assertIn("lease is held by another account", out)
        self.assertNotIn(secret, out)
        self.assertNotIn("feat: x", out)

    def test_bot_app_author_matches_bot_lease_login(self) -> None:
        with FakeHub((200, lease_view("l-bot1", login="p90-helper[bot]"))) as hub:
            rc, msg = lease_check.check(
                "p90-helper[bot]",
                commit("feat: s0900", trailers="Lease: l-bot1"),
                OPENED_AT,
                hub.url,
                **FAST,
            )
        self.assertEqual(rc, lease_check.OK, msg)


def _job_block(text: str, job: str) -> str:
    m = re.search(rf"^  {re.escape(job)}:\n((?:    .*\n|\s*\n)+)", text, re.M)
    if not m:
        raise AssertionError(f"job {job} not found in ci.yml")
    return m.group(1)


class LeaseCheckWorkflow(unittest.TestCase):
    def test_case13_workflow_runs_lease_check_on_pull_request_without_secrets(self) -> None:
        text = CI_YML.read_text(encoding="utf-8")
        on_block = re.search(r"^on:\n((?:  .*\n)+)", text, re.M).group(1)
        self.assertRegex(on_block, r"(?m)^  pull_request:")
        job = _job_block(text, "lease-check")
        self.assertIn('name: "Lease check"', job)
        self.assertIn("github.event_name == 'pull_request'", job)
        self.assertNotIn("secrets.", job)
        self.assertNotIn("GITHUB_TOKEN", job)
        self.assertRegex(job, r"permissions:\n\s+contents: read\n")
        self.assertIn("persist-credentials: false", job)
        self.assertIn("${{ github.event.pull_request.user.login }}", job)
        self.assertIn('git log -z --format=%B "$BASE_SHA..$HEAD_SHA"', job)
        self.assertIn("scripts/lease_check.py", job)
        self.assertIn("PR_OPENED_AT: ${{ github.event.pull_request.created_at }}", job)
        self.assertIn('--opened-at "$PR_OPENED_AT"', job)
        for forbidden in ("certify", "p90 eval", "check-model"):
            self.assertNotIn(forbidden, job)
        rollup = _job_block(text, "check")
        self.assertIn("lease-check", rollup)


if __name__ == "__main__":
    unittest.main()
