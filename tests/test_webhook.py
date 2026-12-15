"""Unit tests for P90 live webhook telemetry and the --webhook CLI flags."""
from __future__ import annotations

import contextlib
import http.server
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.cli import main as p90_main  # noqa: E402
from p90.webhook import (  # noqa: E402
    check_config_permissions,
    emit_webhook_event,
    load_webhook_config,
    sanitize_payload,
    validate_webhook_url,
)

_NO_ENV = {"P90_WEBHOOK_TOKEN": "", "P90_WEBHOOK_URL": "", "P90_WEBHOOK_CONFIG": ""}
FIXTURE_A = "fixture-a-not-real"
FIXTURE_B = "fixture-b-not-real"


def _cfg(url: str, bearer: str, **extra: str) -> dict:
    out = {"url": url, **extra}
    out["token"] = bearer
    return out


def _write_config(path: Path, data: dict, mode: int = 0o600) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    os.chmod(path, mode)
    return path


class _RecordingServer:
    def __init__(self, *, status: int = 200, response: dict | None = None, headers: dict | None = None) -> None:
        self.requests: list[dict] = []
        outer = self
        body_out = json.dumps(response or {"ok": True, "revision": 7}).encode("utf-8")

        class _Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                outer.requests.append(
                    {
                        "method": self.command,
                        "path": self.path,
                        "auth": self.headers.get("Authorization"),
                        "body": json.loads(self.rfile.read(length).decode("utf-8")) if length else None,
                    }
                )
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body_out)))
                for key, val in (headers or {}).items():
                    self.send_header(key, val)
                self.end_headers()
                self.wfile.write(body_out)

            do_DELETE = do_POST  # noqa: N815

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/p90/api/webhook/agent"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> _RecordingServer:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def _read_request(conn: socket.socket) -> None:
    """Read headers and the declared body so closing the socket never resets the connection."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(65536)
        if not chunk:
            return
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    length = 0
    for line in head.split(b"\r\n")[1:]:
        name, _, value = line.partition(b":")
        if name.strip().lower() == b"content-length":
            length = int(value.strip())
    while len(body) < length:
        chunk = conn.recv(65536)
        if not chunk:
            return
        body += chunk


class _GarbageServer:
    """Answers every connection with fixed raw bytes (default: not an HTTP status line)."""

    def __init__(self, reply: bytes = b"GARBAGE\r\n\r\n") -> None:
        self.reply = reply
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(4)
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}/hook"
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                _read_request(conn)
                conn.sendall(self.reply)
                conn.shutdown(socket.SHUT_WR)

    def __enter__(self) -> _GarbageServer:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.sock.close()


class _SlowServer:
    """Reads each request, then answers one byte at a time forever (`drip`), or never (`drip=None`)."""

    def __init__(self, drip: float | None = None) -> None:
        self.drip = drip
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}/hook"
        self.stop = threading.Event()
        self.received = threading.Event()
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._hold, args=(conn,), daemon=True).start()

    def _hold(self, conn: socket.socket) -> None:
        with conn:
            _read_request(conn)
            self.received.set()
            reply = b"HTTP/1.1 200 OK\r\n" + b"X-Slow: " + b"a" * 100_000
            for byte in reply if self.drip else ():
                if self.stop.wait(self.drip):
                    return
                try:
                    conn.sendall(bytes([byte]))
                except OSError:
                    return
            self.stop.wait()

    def __enter__(self) -> _SlowServer:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop.set()
        self.sock.close()


class TestWebhookConfig(unittest.TestCase):
    def test_validate_url_allows_https_and_loopback_http_only(self) -> None:
        self.assertEqual(validate_webhook_url("https://example.org/hook"), "https://example.org/hook")
        self.assertEqual(validate_webhook_url("http://127.0.0.1:8794/hook"), "http://127.0.0.1:8794/hook")
        for bad in ("", "http://example.org/hook", "ftp://example.org/hook", "https:///nohost"):
            with self.assertRaises(ValueError, msg=bad):
                validate_webhook_url(bad)

    def test_config_must_be_0600(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX permissions only")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
            cfg = _write_config(Path(tmp) / "cfg.json", _cfg("https://example.org/h", FIXTURE_A), 0o644)
            self.assertTrue(check_config_permissions(cfg))
            with self.assertRaises(ValueError):
                load_webhook_config(cfg)
            os.chmod(cfg, 0o600)
            self.assertEqual(check_config_permissions(cfg), [])
            self.assertEqual(load_webhook_config(cfg)["url"], "https://example.org/h")

    def test_env_bearer_wins_and_missing_file_is_unconfigured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            with mock.patch.dict(os.environ, _NO_ENV):
                self.assertIsNone(load_webhook_config(missing))
            env = {**_NO_ENV, "P90_WEBHOOK_TOKEN": FIXTURE_A, "P90_WEBHOOK_URL": "https://example.org/h"}
            with mock.patch.dict(os.environ, env):
                cfg = load_webhook_config(missing)
            self.assertEqual((cfg["url"], cfg["token"]), ("https://example.org/h", FIXTURE_A))

    def test_bearer_with_newline_is_rejected_without_echo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
            cfg = _write_config(Path(tmp) / "c.json", _cfg("https://example.org/h", FIXTURE_A + "\nX"))
            res = emit_webhook_event({"stage": "claimed"}, config_path=cfg)
        self.assertEqual((res["sent"], res["reason"]), (False, "invalid_config"))
        self.assertNotIn(FIXTURE_A, json.dumps(res))
        with mock.patch.dict(os.environ, {**_NO_ENV, "P90_WEBHOOK_TOKEN": FIXTURE_B + " y"}):
            res = emit_webhook_event({"stage": "claimed"})
        self.assertEqual(res["reason"], "invalid_config")
        self.assertNotIn(FIXTURE_B, json.dumps(res))

    def test_sanitize_drops_unknown_keys_and_bad_stage(self) -> None:
        raw = {"stage": "hacked", "skill_id": "x", "note": "", "secret": FIXTURE_A}
        out = sanitize_payload(raw, {"handle": "alice"})
        self.assertEqual(out, {"stage": "authoring", "skill_id": "x", "contributor_handle": "alice"})

    def test_sanitize_cuts_local_paths_from_notes(self) -> None:
        raw = {"stage": "failed", "note": "Not certified: MISSING-TARGET /home/someone/repo/results/x/heldout.json"}
        self.assertEqual(sanitize_payload(raw, {})["note"], "Not certified: MISSING-TARGET heldout.json")
        win = {"stage": "failed", "note": r"missing C:\Users\someone\repo\x.json here"}
        self.assertEqual(sanitize_payload(win, {})["note"], "missing x.json here")


class TestEmit(unittest.TestCase):
    def test_unconfigured_invalid_and_offline_never_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
            res = emit_webhook_event({"stage": "authoring"}, config_path=Path(tmp) / "none.json")
            self.assertEqual((res["sent"], res["reason"]), (False, "unconfigured"))

            bad = _write_config(Path(tmp) / "bad.json", _cfg("http://example.org/h", FIXTURE_A))
            res = emit_webhook_event({"stage": "authoring"}, config_path=bad)
            self.assertEqual((res["sent"], res["reason"]), (False, "invalid_config"))

            off = _write_config(Path(tmp) / "off.json", _cfg("http://127.0.0.1:9/h", FIXTURE_B))
            res = emit_webhook_event({"stage": "authoring"}, config_path=off, timeout=1)
            self.assertEqual((res["sent"], res["reason"]), (False, "request_failed"))
            self.assertNotIn(FIXTURE_B, json.dumps(res))
            with self.assertRaises(RuntimeError):
                emit_webhook_event({"stage": "authoring"}, config_path=off, timeout=1, strict=True)

    def test_deadline_bounds_a_send_to_a_hub_that_trickles(self) -> None:
        """A2-r1 #46 F1: one byte every 0.2 s never trips a 1 s read timeout, but the deadline ends it."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV), _SlowServer(drip=0.2) as hub:
            cfg = _write_config(Path(tmp) / "slow.json", _cfg(hub.url, FIXTURE_A))
            started = time.monotonic()
            res = emit_webhook_event({"stage": "authoring"}, config_path=cfg, timeout=1, deadline=1.5)
            self.assertLess(time.monotonic() - started, 4)
            self.assertEqual((res["sent"], res["reason"]), (False, "request_failed"))

    def test_http_error_is_reported_not_raised(self) -> None:
        with _RecordingServer(status=401, response={"error": "bad bearer"}) as srv:
            with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
                cfg = _write_config(Path(tmp) / "c.json", _cfg(srv.url, FIXTURE_A))
                res = emit_webhook_event({"stage": "claimed"}, config_path=cfg)
        self.assertFalse(res["sent"])
        self.assertIn("401", res["error"])
        self.assertIn("bad bearer", res["error"])

    def test_bad_status_line_is_reported_not_raised(self) -> None:
        with _GarbageServer() as srv, tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
            cfg = _write_config(Path(tmp) / "c.json", _cfg(srv.url, FIXTURE_A))
            res = emit_webhook_event({"stage": "claimed"}, config_path=cfg, timeout=2)
        self.assertEqual((res["sent"], res["reason"]), (False, "request_failed"))
        self.assertNotIn(FIXTURE_A, json.dumps(res))

    def test_truncated_error_body_and_deep_json_are_reported_not_raised(self) -> None:
        replies = (
            b"HTTP/1.1 500 Oops\r\nContent-Length: 100\r\n\r\nshort",
            b"HTTP/1.1 401 No\r\nContent-Length: 200000\r\n\r\n" + b"[" * 200000,
            b"HTTP/1.1 200 OK\r\nContent-Length: 200000\r\n\r\n" + b"[" * 200000,
        )
        for reply in replies:
            with _GarbageServer(reply) as srv, tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
                cfg = _write_config(Path(tmp) / "c.json", _cfg(srv.url, FIXTURE_A))
                res = emit_webhook_event({"stage": "claimed"}, config_path=cfg, timeout=2)
            self.assertEqual((res["sent"], res["reason"]), (False, "request_failed"), reply[:20])
            self.assertNotIn(FIXTURE_A, json.dumps(res))

    def test_redirect_is_refused_and_bearer_not_forwarded(self) -> None:
        with _RecordingServer() as other:
            with _RecordingServer(status=302, headers={"Location": other.url}) as hub:
                with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
                    cfg = _write_config(Path(tmp) / "c.json", _cfg(hub.url, FIXTURE_A))
                    res = emit_webhook_event({"stage": "claimed"}, config_path=cfg)
        self.assertFalse(res["sent"])
        self.assertIn("302", res["error"])
        self.assertEqual(len(hub.requests), 1)
        self.assertEqual(other.requests, [])

    def test_webhook_emit_cli_posts_bearer_and_payload(self) -> None:
        with _RecordingServer(response={"ok": True, "revision": 3}) as srv:
            with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
                cfg = _write_config(Path(tmp) / "c.json", _cfg(srv.url, FIXTURE_A, handle="alice"))
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = p90_main(
                        ["webhook-emit", "--stage", "dev_eval", "--skill", "demo", "--passed", "4",
                         "--total", "5", "--config", str(cfg), "--strict", "--json"]
                    )
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(buf.getvalue())["sent"])
        req = srv.requests[0]
        self.assertEqual(req["auth"], f"Bearer {FIXTURE_A}")
        self.assertEqual(
            req["body"],
            {"stage": "dev_eval", "skill_id": "demo", "passed": 4, "total": 5, "contributor_handle": "alice"},
        )

    def test_webhook_emit_cli_strict_fails_when_unconfigured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, _NO_ENV):
            with contextlib.redirect_stdout(io.StringIO()):
                missing = str(Path(tmp) / "none.json")
                self.assertEqual(p90_main(["webhook-emit", "--stage", "claimed", "--config", missing]), 0)
                self.assertEqual(p90_main(["webhook-emit", "--stage", "claimed", "--config", missing, "--strict"]), 1)


class TestEvalCertifyFlags(unittest.TestCase):
    _FAKE_EVAL = {
        "summary": {
            "passed": 30,
            "total": 30,
            "failures": 0,
            "zero_failures": True,
            "pass_rate": 100.0,
            "avg_attempts": 1.0,
            "avg_latency_ms": 120.0,
            "median_tok_per_sec": 90.0,
        }
    }

    def _run(self, argv: list[str], cfg_env: dict) -> int:
        with (
            mock.patch.dict(os.environ, cfg_env),
            mock.patch("p90.cli.evaluate_skill", return_value=self._FAKE_EVAL),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return p90_main(argv)

    def test_eval_and_certify_emit_progress_events(self) -> None:
        with _RecordingServer(response={"ok": True, "revision": 21}) as srv:
            with tempfile.TemporaryDirectory() as tmp:
                troot = Path(tmp) / "repo"
                (troot / "skills").mkdir(parents=True)
                shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
                shutil.copytree(ROOT / "results", troot / "results")
                shutil.copytree(ROOT / "registry", troot / "registry")
                cfg = _write_config(Path(tmp) / "outside" / "c.json", _cfg(srv.url, FIXTURE_A))
                env = {**_NO_ENV, "P90_WEBHOOK_CONFIG": str(cfg)}
                with mock.patch("p90.cli.repo_root", return_value=troot):
                    rc_eval = self._run(
                        ["eval", "conventional-commit", "--mode", "distilled", "--split", "dev", "--webhook",
                         "--teacher-model", "teacher-x", "--quiet"],
                        env,
                    )
                    rc_cert = self._run(["certify", "conventional-commit", "--webhook"], env)
                    rc_json = self._run(["certify", "conventional-commit", "--webhook", "--json"], env)
                    rc_plain = self._run(["eval", "conventional-commit", "--mode", "distilled", "--quiet"], env)
        self.assertEqual((rc_eval, rc_cert, rc_json, rc_plain), (0, 0, 0, 0))
        self.assertEqual(
            [r["body"]["stage"] for r in srv.requests], ["dev_eval", "dev_eval", "certified", "certified"]
        )
        self.assertEqual(srv.requests[0]["body"]["model"], "teacher-x")
        self.assertEqual(srv.requests[1]["body"]["passed"], 30)
        self.assertEqual(srv.requests[2]["body"]["fulfills_count"], 1)

    def test_eval_succeeds_when_webhook_unconfigured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {**_NO_ENV, "P90_WEBHOOK_CONFIG": str(Path(tmp) / "none.json")}
            rc = self._run(
                ["eval", "conventional-commit", "--mode", "distilled", "--split", "dev", "--webhook", "--quiet"], env
            )
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
