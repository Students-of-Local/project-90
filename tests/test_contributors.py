"""Tests for p90 join, claim, invite and revoke: token files, owner checks and leak-free output."""
from __future__ import annotations

import contextlib
import io
import json
import logging
import os
import shutil
import socket
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.cli import main as p90_main  # noqa: E402
from p90.webhook import admin_contributors_url, check_handle, redact, write_secret_file  # noqa: E402
from tests.test_webhook import _RecordingServer as _Hub  # noqa: E402

FIXTURE_JOIN = "p90c_fixture-join-not-real"
FIXTURE_MINTED = "p90c_fixture-minted-not-real"
FIXTURE_OWNER = "fixture-owner-not-real"
_NO_ENV = {"P90_WEBHOOK_TOKEN": "", "P90_WEBHOOK_URL": "", "P90_WEBHOOK_CONFIG": "", "P90_JOIN_TOKEN": ""}


def _invoke(argv: list[str], stdin: str = "") -> tuple[int, str]:
    """Run the CLI in process; return the exit code and everything it wrote to stdout, stderr and logging."""
    out, err, logs = io.StringIO(), io.StringIO(), io.StringIO()
    handler = logging.StreamHandler(logs)
    root = logging.getLogger()
    old_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    try:
        with mock.patch.object(sys, "stdin", io.StringIO(stdin)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = p90_main(argv)
            except SystemExit as exc:
                rc = int(exc.code or 0)
    finally:
        root.removeHandler(handler)
        root.setLevel(old_level)
    return rc, out.getvalue() + err.getvalue() + logs.getvalue()


def _closed_port_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/p90/api/webhook/agent"


class _ScratchCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p90-contrib-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        env = mock.patch.dict(os.environ, {**_NO_ENV, "HOME": str(self.tmp / "home")})
        env.start()
        self.addCleanup(env.stop)

    def _config(self, url: str, token: str, name: str = "agent-webhook.json") -> Path:
        path = self.tmp / "cfg" / name
        write_secret_file(path, json.dumps({"url": url, "token": token, "handle": "octo-cat"}))
        return path

    def _assert_no_secret(self, text: str, *secrets: str) -> None:
        for value in secrets:
            self.assertNotIn(value, text)


class JoinTests(_ScratchCase):
    def test_join_from_stdin_saves_0600_file_outside_repo(self) -> None:
        cfg = self.tmp / "cfg" / "agent-webhook.json"
        with _Hub() as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--url", hub.url, "--config", str(cfg)], FIXTURE_JOIN + "\n")
        self.assertEqual(rc, 0, text)
        self.assertEqual(stat.S_IMODE(cfg.stat().st_mode), 0o600)
        self.assertFalse(cfg.resolve().is_relative_to(ROOT.resolve()))
        self.assertEqual(json.loads(cfg.read_text())["token"], FIXTURE_JOIN)
        self.assertEqual(len(hub.requests), 1)
        self.assertEqual(hub.requests[0]["auth"], f"Bearer {FIXTURE_JOIN}")
        self.assertEqual(hub.requests[0]["body"]["stage"], "joined")
        self.assertEqual(hub.requests[0]["body"]["contributor_handle"], "octo-cat")
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_join_from_token_file(self) -> None:
        src = write_secret_file(self.tmp / "in" / "join.token", FIXTURE_JOIN + "\n")
        cfg = self.tmp / "cfg" / "agent-webhook.json"
        with _Hub() as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--token-file", str(src), "--url", hub.url, "--config", str(cfg)])
        self.assertEqual(rc, 0, text)
        self.assertEqual(hub.requests[0]["auth"], f"Bearer {FIXTURE_JOIN}")
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_join_from_environment(self) -> None:
        cfg = self.tmp / "cfg" / "agent-webhook.json"
        with _Hub() as hub, mock.patch.dict(os.environ, {"P90_JOIN_TOKEN": FIXTURE_JOIN}):
            rc, text = _invoke(["join", "--handle", "octo-cat", "--url", hub.url, "--config", str(cfg)])
        self.assertEqual(rc, 0, text)
        self.assertEqual(hub.requests[0]["auth"], f"Bearer {FIXTURE_JOIN}")
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_join_refuses_config_inside_repo_before_network(self) -> None:
        cfg = ROOT / "p90-join-test-config.json"
        self.addCleanup(cfg.unlink, missing_ok=True)
        with _Hub() as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--url", hub.url, "--config", str(cfg)], FIXTURE_JOIN)
        self.assertEqual(rc, 2, text)
        self.assertEqual(hub.requests, [])
        self.assertFalse(cfg.exists())
        self.assertIn("inside the git repository", text)
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_join_refuses_symlinked_config(self) -> None:
        real = self.tmp / "elsewhere.json"
        link = self.tmp / "cfg" / "agent-webhook.json"
        link.parent.mkdir(parents=True)
        link.symlink_to(real)
        with _Hub() as hub:
            rc, _ = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--url", hub.url, "--config", str(link)], FIXTURE_JOIN)
        self.assertEqual(rc, 2)
        self.assertEqual(hub.requests, [])
        self.assertFalse(real.exists())

    def test_join_without_token_is_refused(self) -> None:
        with _Hub() as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--url", hub.url, "--config", str(self.tmp / "c.json")])
        self.assertEqual(rc, 2)
        self.assertIn("MISSING TOKEN", text)
        self.assertEqual(hub.requests, [])

    def test_join_rejected_by_hub_saves_nothing_and_redacts(self) -> None:
        cfg = self.tmp / "cfg" / "agent-webhook.json"
        with _Hub(status=401, response={"error": f"bad token {FIXTURE_JOIN}"}) as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--url", hub.url, "--config", str(cfg)], FIXTURE_JOIN)
        self.assertEqual(rc, 1, text)
        self.assertFalse(cfg.exists())
        self.assertIn("HTTP 401", text)
        self.assertIn("[redacted]", text)
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_token_on_argv_is_rejected_without_echo(self) -> None:
        for argv in (
            ["join", "--handle", "octo-cat", f"--token={FIXTURE_JOIN}"],
            ["join", "--handle", "octo-cat", "--token", FIXTURE_JOIN],
            ["join", "--handle", "octo-cat", FIXTURE_JOIN],
        ):
            rc, text = _invoke(argv)
            self.assertEqual(rc, 2, argv)
            self._assert_no_secret(text, FIXTURE_JOIN)

    def test_token_in_any_argv_form_is_never_echoed(self) -> None:
        cfg = str(self.tmp / "c.json")
        missing = str(self.tmp / FIXTURE_JOIN)
        for argv in (
            ["join", "--handle", "octo-cat", "--token-file", FIXTURE_JOIN, "--config", cfg],
            ["join", "--handle", "octo-cat", f"--token-f={FIXTURE_JOIN}", "--config", cfg],
            ["join", "--handle", "octo-cat", "--token-file", missing, "--config", cfg],
            ["join", "--handle", FIXTURE_JOIN, "--token-stdin", "--config", cfg],
            ["join", f"--handle={FIXTURE_JOIN}", "--token-stdin", "--config", cfg],
            ["join", "--handle", "octo-cat", f"-x{FIXTURE_JOIN}"],
            ["join", f"-x{FIXTURE_JOIN}", "--handle", "octo-cat"],
        ):
            with self.subTest(argv=argv[1:4]):
                rc, text = _invoke(argv, "p90c_other-stdin-token\n")
                self.assertEqual(rc, 2, text)
                self.assertIn("[redacted]", text)
                self._assert_no_secret(text, FIXTURE_JOIN)
        # Round 2 M2: the owner commands echoed a token-like handle in "Invalid GitHub handle".
        for argv in (["invite", FIXTURE_JOIN, "--config", cfg], ["revoke", FIXTURE_JOIN, "--config", cfg]):
            with self.subTest(argv=argv[:2]):
                rc, text = _invoke(argv)
                self.assertIn(rc, (1, 2), text)
                self.assertIn("[redacted]", text)
                self._assert_no_secret(text, FIXTURE_JOIN)

    def test_option_names_stay_readable_in_usage_errors(self) -> None:
        rc, text = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--token-file", "x"])
        self.assertEqual(rc, 2)
        self.assertIn("--token-file", text)
        self.assertIn("--token-stdin", text)

    def test_hub_reply_echoing_token_is_redacted_on_success(self) -> None:
        cfg = self.tmp / "cfg" / "agent-webhook.json"
        with _Hub(response={"ok": True, "revision": f"r1 {FIXTURE_JOIN}"}) as hub:
            rc, text = _invoke(["join", "--handle", "octo-cat", "--token-stdin", "--url", hub.url, "--config", str(cfg)], FIXTURE_JOIN)
        self.assertEqual(rc, 0, text)
        self.assertIn("revision r1 [redacted]", text)
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_bad_handle_or_plain_http_url_is_refused(self) -> None:
        cfg = str(self.tmp / "c.json")
        for argv in (["--handle", "bad/handle"], ["--handle", "octo-cat", "--url", "http://hub.example/p90/api/webhook/agent"]):
            rc, text = _invoke(["join", *argv, "--token-stdin", "--config", cfg], FIXTURE_JOIN)
            self.assertEqual(rc, 2, text)
            self.assertIn("JOIN REFUSED", text)


class OwnerCommandTests(_ScratchCase):
    def test_revoke_without_owner_config_is_refused_before_network(self) -> None:
        with _Hub() as hub:
            rc, text = _invoke(["revoke", "octo-cat", "--config", str(self.tmp / "missing.json")])
        self.assertEqual(rc, 2, text)
        self.assertIn("No owner token", text)
        self.assertEqual(hub.requests, [])

    def test_revoke_with_contributor_token_is_refused_before_network(self) -> None:
        with _Hub() as hub:
            cfg = self._config(hub.url, FIXTURE_JOIN)
            rc, text = _invoke(["revoke", "octo-cat", "--config", str(cfg)])
        self.assertEqual(rc, 2, text)
        self.assertEqual(hub.requests, [])
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_revoke_reply_echoing_owner_token_is_redacted(self) -> None:
        for extra in ([], ["--json"]):
            with self.subTest(extra=extra), _Hub(response={"ok": True, "revoked_utc": f"2026-01-01 {FIXTURE_OWNER}"}) as hub:
                cfg = self._config(hub.url, FIXTURE_OWNER)
                rc, text = _invoke(["revoke", "octo-cat", "--config", str(cfg), *extra])
                self.assertEqual(rc, 0, text)
                self.assertIn("2026-01-01 [redacted]", text)
                self._assert_no_secret(text, FIXTURE_OWNER)

    def test_revoke_with_owner_token_sends_delete(self) -> None:
        with _Hub(response={"ok": True, "revoked_utc": "2026-01-01T00:00:00Z"}) as hub:
            cfg = self._config(hub.url, FIXTURE_OWNER)
            rc, text = _invoke(["revoke", "octo-cat", "--config", str(cfg)])
        self.assertEqual(rc, 0, text)
        self.assertEqual(hub.requests, [{"method": "DELETE", "path": "/p90/api/admin/contributors/octo-cat", "auth": f"Bearer {FIXTURE_OWNER}", "body": None}])
        self._assert_no_secret(text, FIXTURE_OWNER)

    def test_delete_without_body_works_on_both_send_paths(self) -> None:
        # Round 2 M3: main's deadline sender and revoke's bodiless DELETE share `_post_json`.
        from p90.webhook import _post_json
        for deadline in (None, 5.0):
            with self.subTest(deadline=deadline), _Hub(response={"ok": True, "revoked_utc": "2026-01-01T00:00:00Z"}) as hub:
                url = hub.url.replace("/webhook/agent", "/admin/contributors/octo-cat")
                res = _post_json(url, FIXTURE_OWNER, None, 5, deadline, method="DELETE")
            self.assertEqual(res["revoked_utc"], "2026-01-01T00:00:00Z")
            self.assertEqual(hub.requests, [{"method": "DELETE", "path": "/p90/api/admin/contributors/octo-cat", "auth": f"Bearer {FIXTURE_OWNER}", "body": None}])

    def test_invite_saves_minted_token_0600_and_never_prints_it(self) -> None:
        for extra in ([], ["--json"]):
            out = self.tmp / "invites" / f"octo-cat{len(extra)}.token"
            with _Hub(response={"handle": "octo-cat", "token": FIXTURE_MINTED}) as hub:
                cfg = self._config(hub.url, FIXTURE_OWNER)
                rc, text = _invoke(["invite", "octo-cat", "--config", str(cfg), "--token-out", str(out), *extra])
            self.assertEqual(rc, 0, text)
            self.assertEqual(out.read_text().strip(), FIXTURE_MINTED)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
            self.assertEqual(hub.requests[0]["method"], "POST")
            self.assertEqual(hub.requests[0]["path"], "/p90/api/admin/contributors")
            self.assertEqual(hub.requests[0]["body"]["handle"], "octo-cat")
            self.assertIn(str(out), text)
            self._assert_no_secret(text, FIXTURE_MINTED, FIXTURE_OWNER)

    def test_invite_hub_error_echoing_owner_token_is_redacted(self) -> None:
        out = self.tmp / "invites" / "octo-cat.token"
        with _Hub(status=403, response={"error": f"denied for {FIXTURE_OWNER}"}) as hub:
            cfg = self._config(hub.url, FIXTURE_OWNER)
            rc, text = _invoke(["invite", "octo-cat", "--config", str(cfg), "--token-out", str(out)])
        self.assertEqual(rc, 1, text)
        self.assertIn("[redacted]", text)
        self.assertFalse(out.exists())
        self._assert_no_secret(text, FIXTURE_OWNER)

    def test_invite_without_token_in_response_saves_nothing(self) -> None:
        out = self.tmp / "invites" / "octo-cat.token"
        with _Hub(response={"handle": "octo-cat"}) as hub:
            cfg = self._config(hub.url, FIXTURE_OWNER)
            rc, text = _invoke(["invite", "octo-cat", "--config", str(cfg), "--token-out", str(out)])
        self.assertEqual(rc, 1, text)
        self.assertIn("no usable contributor token", text)
        self.assertFalse(out.exists())

    def test_invite_token_out_inside_repo_is_refused_before_network(self) -> None:
        out = ROOT / "p90-invite-test.token"
        self.addCleanup(out.unlink, missing_ok=True)
        with _Hub(response={"token": FIXTURE_MINTED}) as hub:
            cfg = self._config(hub.url, FIXTURE_OWNER)
            rc, _ = _invoke(["invite", "octo-cat", "--config", str(cfg), "--token-out", str(out)])
        self.assertEqual(rc, 1)
        self.assertEqual(hub.requests, [])
        self.assertFalse(out.exists())


class ClaimTests(_ScratchCase):
    def test_claim_posts_claimed_stage(self) -> None:
        with _Hub() as hub:
            cfg = self._config(hub.url, FIXTURE_JOIN)
            rc, text = _invoke(["claim", "group-7", "--config", str(cfg)])
        self.assertEqual(rc, 0, text)
        body = hub.requests[0]["body"]
        self.assertEqual((body["stage"], body["group_id"]), ("claimed", "group-7"))
        self.assertNotIn("skill_id", body)
        self._assert_no_secret(text, FIXTURE_JOIN)

    def test_claim_skill_sets_skill_id(self) -> None:
        with _Hub() as hub:
            rc, text = _invoke(["claim", "chmod-symbolic-calc", "--skill", "--config", str(self._config(hub.url, FIXTURE_JOIN))])
        self.assertEqual(rc, 0, text)
        self.assertEqual(hub.requests[0]["body"]["skill_id"], "chmod-symbolic-calc")
        self.assertNotIn("group_id", hub.requests[0]["body"])

    def test_claim_with_hub_down_exits_1(self) -> None:
        cfg = self._config(_closed_port_url(), FIXTURE_JOIN)
        rc, text = _invoke(["claim", "group-7", "--config", str(cfg)])
        self.assertEqual(rc, 1, text)
        self.assertIn("request_failed", text)

    def test_claim_error_echoing_token_is_redacted(self) -> None:
        for extra in ([], ["--json"]):
            with _Hub(status=401, response={"error": f"bad {FIXTURE_JOIN}"}) as hub:
                cfg = self._config(hub.url, FIXTURE_JOIN)
                rc, text = _invoke(["claim", "group-7", "--config", str(cfg), *extra])
            self.assertEqual(rc, 1, text)
            self.assertIn("[redacted]", text)
            self._assert_no_secret(text, FIXTURE_JOIN)


class ClaimHubFieldTests(_ScratchCase):
    def test_claim_success_echoing_token_is_redacted(self) -> None:
        for extra in ([], ["--json"]):
            with self.subTest(extra=extra), _Hub(response={"ok": True, "revision": f"r1 {FIXTURE_JOIN}"}) as hub:
                cfg = self._config(hub.url, FIXTURE_JOIN)
                rc, text = _invoke(["claim", "group-7", "--config", str(cfg), *extra])
                self.assertEqual(rc, 0, text)
                self.assertIn("[redacted]", text)
                self._assert_no_secret(text, FIXTURE_JOIN)


class SecretDirTests(unittest.TestCase):
    def test_every_new_ancestor_dir_is_0700(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="p90-dirs-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        os.chmod(tmp, 0o755)
        old_umask = os.umask(0o022)
        try:
            write_secret_file(tmp / "a" / "b" / "c" / "t.token", "x\n")
        finally:
            os.umask(old_umask)
        for d in (tmp / "a", tmp / "a" / "b", tmp / "a" / "b" / "c"):
            self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700, d)
        self.assertEqual(stat.S_IMODE(tmp.stat().st_mode), 0o755)
        self.assertEqual(stat.S_IMODE((tmp / "a" / "b" / "c" / "t.token").stat().st_mode), 0o600)


class HelperTests(unittest.TestCase):
    def test_redact_replaces_each_secret(self) -> None:
        self.assertEqual(redact("a SECRET1 b SECRET2", "SECRET1", None, "SECRET2"), "a [redacted] b [redacted]")
        self.assertEqual(redact("nothing here", ""), "nothing here")

    def test_check_handle(self) -> None:
        self.assertEqual(check_handle(" octo-cat "), "octo-cat")
        for bad in ("", "-x", "x-", "a--b", "a/b", "x" * 40):
            with self.assertRaises(ValueError):
                check_handle(bad)

    def test_admin_url_mapping(self) -> None:
        self.assertEqual(admin_contributors_url("https://h.example/p90/api/webhook/agent"), "https://h.example/p90/api/admin/contributors")
        with self.assertRaises(ValueError):
            admin_contributors_url("https://h.example/p90/api/other")


if __name__ == "__main__":
    unittest.main()
