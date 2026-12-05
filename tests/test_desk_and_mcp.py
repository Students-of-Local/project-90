"""Unit tests for p90.desk CLI client and p90.mcp_server stdio MCP server (local fake hub, no network)."""
from __future__ import annotations

import http.server
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from p90.desk import (
    DeskError,
    build_prompt,
    claim_unit,
    lease_unit,
    list_units,
    publish_sample_units,
    release_lease,
    scaffold_unit,
)
from p90.mcp_server import serve_stdio


class FakeDeskHub:
    def __init__(self, *, support_claim: bool = True) -> None:
        self.support_claim = support_claim
        self.units: dict[str, dict] = {
            "s0001": {"id": "s0001", "task_id": "5", "group": "11", "level": "sample", "holders": 0, "lease_until_utc": None},
            "s0002": {
                "id": "s0002", "task_id": "21", "group": "43", "level": "sample", "holders": 0, "lease_until_utc": None,
                "title": "Billing Clerks", "statement": "Verify billing totals.",
            },
        }
        self.leases: dict[str, dict] = {}
        self.seen_requests: list[tuple[str, str, dict | None]] = []
        self.upserted_batches: list[list[dict]] = []
        hub = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _reply(self, status: int, body: dict) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                hub.seen_requests.append(("GET", self.path, None))
                if self.path.startswith("/p90/api/desk"):
                    self._reply(200, {"ok": True, "units": list(hub.units.values())})
                    return
                self._reply(404, {"error": "Not found"})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                hub.seen_requests.append(("POST", self.path, body))
                if self.path == "/p90/api/desk/units":
                    if self.headers.get("Authorization") != "Bearer admin-tok":
                        self._reply(401, {"error": "unauthorized"})
                        return
                    hub.upserted_batches.append(body.get("units") or [])
                    self._reply(200, {"ok": True, "upserted": len(body.get("units") or [])})
                    return
                if self.path == "/p90/api/desk/claim":
                    if not hub.support_claim:
                        self._reply(404, {"error": "Not found"})
                        return
                    group = body.get("group") or ""
                    for u in hub.units.values():
                        if u["holders"] == 0 and (not group or u["group"] == group):
                            u["holders"] = 1
                            lid = f"l-{u['id']}"
                            login = "my-bot[bot]" if body.get("auth_type") == "github_app" else "alice"
                            hub.leases[lid] = {"lease_id": lid, "unit_id": u["id"], "login": login}
                            self._reply(201, {
                                "ok": True, "lease_id": lid, "unit_id": u["id"], "login": login,
                                "expires_utc": "2026-12-07T00:00:00Z", "prompt_url": None, "unit": u,
                            })
                            return
                    self._reply(404, {"error": "no open units available"})
                    return
                if self.path == "/p90/api/desk/lease":
                    uid = body.get("unit_id")
                    u = hub.units.get(uid)
                    if not u:
                        self._reply(404, {"error": "unit not found"})
                        return
                    u["holders"] = 1
                    lid = f"l-{uid}"
                    hub.leases[lid] = {"lease_id": lid, "unit_id": uid, "login": "alice"}
                    self._reply(201, {
                        "ok": True, "lease_id": lid, "unit_id": uid, "login": "alice",
                        "expires_utc": "2026-12-07T00:00:00Z", "prompt_url": None, "unit": u,
                    })
                    return
                if self.path == "/p90/api/desk/release":
                    lid = body.get("lease_id")
                    if lid not in hub.leases:
                        self._reply(404, {"error": "lease not found"})
                        return
                    uid = hub.leases[lid]["unit_id"]
                    hub.units[uid]["holders"] = 0
                    self._reply(200, {"ok": True, "released": True, "lease_id": lid, "active": False})
                    return
                self._reply(404, {"error": "Not found"})

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/p90/api"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def __enter__(self) -> FakeDeskHub:
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class DeskClientTest(unittest.TestCase):
    def test_list_claim_release_and_fallback_plus_enrichment(self) -> None:
        with FakeDeskHub(support_claim=True) as hub:
            units = list_units(hub.url, open_only=True)
            self.assertEqual(len(units), 2)
            # s0001 lacks title/statement on fake hub, enriched locally from research/frame/sample.jsonl.
            self.assertEqual(units[0]["title"], "Sales Managers")
            self.assertIn("project sales", units[0]["statement"])

            claimed = claim_unit("jwt.token.val", api_base=hub.url, group="43", auth_type="github_app")
            self.assertEqual(claimed["unit_id"], "s0002")
            self.assertEqual(claimed["login"], "my-bot[bot]")

            released = release_lease(claimed["lease_id"], "jwt.token.val", api_base=hub.url, auth_type="github_app")
            self.assertTrue(released["released"])

        # Backwards-compatible fallback when /desk/claim returns 404.
        with FakeDeskHub(support_claim=False) as hub:
            claimed = claim_unit("pat-tok", api_base=hub.url)
            self.assertEqual(claimed["unit_id"], "s0001")
            self.assertEqual(claimed["unit"]["title"], "Sales Managers")

    def test_prompts_scaffold_and_publish(self) -> None:
        self.assertIn("/desk/claim", build_prompt("gemini-tasks"))
        self.assertIn("github_app", build_prompt("github-bot"))
        mcp_cfg = json.loads(build_prompt("mcp"))
        self.assertEqual(mcp_cfg["mcpServers"]["p90"]["args"], ["-m", "p90", "mcp"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills" / "_template").mkdir(parents=True)
            (root / "skills" / "_template" / "SKILL.md").write_text("# template\n", encoding="utf-8")
            dest = scaffold_unit({"id": "s0999"}, root=root)
            self.assertTrue((dest / "SKILL.md").is_file())
            with self.assertRaises(DeskError):
                scaffold_unit({"id": "../evil"}, root=root)

        with FakeDeskHub() as hub:
            res = publish_sample_units("admin-tok", api_base=hub.url, limit=3)
            self.assertEqual(res, {"ok": True, "upserted": 3})
            self.assertEqual(len(hub.upserted_batches[0]), 3)
            self.assertTrue(hub.upserted_batches[0][0]["statement"])
            self.assertTrue(hub.upserted_batches[0][0]["prompt_url"].startswith("https://github.com/"))


class McpServerTest(unittest.TestCase):
    def test_stdio_initialize_list_claim_and_search(self) -> None:
        with FakeDeskHub() as hub, mock.patch.dict(os.environ, {"P90_LEASE_TOKEN": "tok-123"}):
            reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "p90_desk_list", "arguments": {"limit": 5}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "p90_desk_claim", "arguments": {"group": "11"}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "p90_search", "arguments": {"query": "commit", "limit": 2}}},
            ]
            stdin = io.StringIO("\n".join(json.dumps(r) for r in reqs) + "\n")
            stdout = io.StringIO()
            rc = serve_stdio(stdin, stdout, api_base=hub.url)
            self.assertEqual(rc, 0)
            replies = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
            self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, 5])
            tool_names = [t["name"] for t in replies[1]["result"]["tools"]]
            self.assertIn("p90_desk_claim", tool_names)
            self.assertIn("p90_search", tool_names)
            claimed = json.loads(replies[3]["result"]["content"][0]["text"])
            self.assertEqual(claimed["unit_id"], "s0001")
            self.assertFalse(replies[3]["result"]["isError"])
            self.assertNotIn("tok-123", stdout.getvalue())
            search_res = json.loads(replies[4]["result"]["content"][0]["text"])
            self.assertTrue(search_res["ok"])

    def test_works_outside_checkout_and_never_echoes_tokens(self) -> None:
        fake_pat = "github_pat_11SECRETTOKENVALUE99999999999999999999999999999999999999999999999999999"
        # Invalid unit_id / lease_id / api_base must never echo raw argument text.
        for bad_call in (
            lambda: lease_unit(fake_pat, "tok-ok", api_base="https://example.invalid/api"),
            lambda: release_lease(fake_pat, "tok-ok", api_base="https://example.invalid/api"),
            lambda: list_units(fake_pat),
        ):
            with self.assertRaises(DeskError) as ctx:
                bad_call()
            self.assertNotIn(fake_pat, str(ctx.exception))

        # Outside a checkout (repo_root raises FileNotFoundError), desk list/claim/lease still succeed.
        with FakeDeskHub(support_claim=True) as hub, mock.patch("p90.desk.repo_root", side_effect=FileNotFoundError("no repo")):
            units = list_units(hub.url, open_only=True)
            self.assertEqual(len(units), 2)
            claimed = claim_unit("tok-outside", api_base=hub.url)
            self.assertEqual(claimed["lease_id"], "l-s0001")
            leased = lease_unit("s0002", "tok-outside", api_base=hub.url)
            self.assertEqual(leased["lease_id"], "l-s0002")

        # Hub echoing the caller token in an error body must be redacted in both desk.py and mcp_server.py.
        echo_err = (401, {"error": f"rejected token {fake_pat} on upstream"})
        with mock.patch("p90.desk._request_json", return_value=echo_err):
            with self.assertRaises(DeskError) as ctx:
                claim_unit(fake_pat, api_base="https://example.invalid/api")
            self.assertNotIn(fake_pat, str(ctx.exception))
            self.assertIn("[redacted]", str(ctx.exception))

        # MCP p90_search falls back to fetch_remote_catalog outside a checkout, and serve_stdio survives errors.
        remote_cat = {"skills": [{"id": "s0001", "title": "Remote Sample", "status": "certified", "statement": "Commit check"}]}
        with (
            mock.patch.dict(os.environ, {"P90_LEASE_TOKEN": fake_pat}),
            mock.patch("p90.mcp_server.repo_root", side_effect=FileNotFoundError("no repo")),
            mock.patch("p90.mcp_server.fetch_remote_catalog", return_value=remote_cat) as mock_fetch,
            mock.patch("p90.desk._request_json", return_value=echo_err),
        ):
            reqs = [
                {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "p90_search", "arguments": {"query": "Remote", "limit": 2}}},
                {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "p90_desk_claim", "arguments": {}}},
            ]
            stdin = io.StringIO("\n".join(json.dumps(r) for r in reqs) + "\n")
            stdout = io.StringIO()
            self.assertEqual(serve_stdio(stdin, stdout, api_base="https://example.invalid/api"), 0)
            mock_fetch.assert_called_once()
            raw_out = stdout.getvalue()
            self.assertNotIn(fake_pat, raw_out)
            replies = [json.loads(line) for line in raw_out.splitlines() if line.strip()]
            self.assertFalse(replies[0]["result"]["isError"])
            self.assertTrue(replies[1]["result"]["isError"])
            self.assertIn("[redacted]", replies[1]["result"]["content"][0]["text"])

        # 405 Method Not Allowed from an older hub falls back to list + lease.
        with FakeDeskHub(support_claim=True) as hub:
            real_req = __import__("p90.desk", fromlist=["_request_json"])._request_json

            def fake_405(url: str, **kwargs):
                if url.endswith("/desk/claim"):
                    return 405, {"error": "Method not allowed"}
                return real_req(url, **kwargs)

            with mock.patch("p90.desk._request_json", side_effect=fake_405):
                claimed = claim_unit("pat-405", api_base=hub.url)
                self.assertEqual(claimed["unit_id"], "s0001")

    def test_scaffold_precheck_and_token_env_redaction(self) -> None:
        from p90 import cli
        from p90.mcp_server import call_tool

        raw_jwt = "eyJhbGciOiJSUzI1NiJ9.eyJpc3MiOiIxMjM0NSJ9.SECRET_SIG_DO_NOT_ECHO"
        # --scaffold outside a checkout must fail before acquiring any lease on the hub.
        with (
            FakeDeskHub(support_claim=True) as hub,
            mock.patch.dict(os.environ, {"P90_LEASE_TOKEN": "tok-ok"}),
            mock.patch("p90.desk.repo_root", side_effect=FileNotFoundError("no repo")),
        ):
            for argv in (
                ["desk", "--api-base", hub.url, "claim", "--scaffold"],
                ["desk", "--api-base", hub.url, "lease", "s0001", "--scaffold"],
            ):
                err = io.StringIO()
                with mock.patch("sys.stderr", err):
                    rc = cli.main(argv)
                self.assertEqual(rc, 1)
                self.assertEqual(hub.leases, {})

        # Passing a raw secret to --token-env or --admin-env must never echo it on CLI stderr or MCP output.
        for argv in (
            ["desk", "claim", "--token-env", raw_jwt],
            ["desk", "publish", "--admin-env", "my-raw-admin-secret-value"],
        ):
            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                rc = cli.main(argv)
            self.assertEqual(rc, 1)
            self.assertNotIn(raw_jwt, err.getvalue())
            self.assertNotIn("my-raw-admin-secret-value", err.getvalue())

        mcp_res = call_tool("p90_desk_claim", {}, token_env=raw_jwt)
        self.assertTrue(mcp_res["isError"])
        self.assertNotIn(raw_jwt, mcp_res["content"][0]["text"])

        # Unsafe reserved scaffold ids are rejected.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills" / "_template").mkdir(parents=True)
            for bad_id in (".", "..", "_template"):
                with self.assertRaises(DeskError):
                    scaffold_unit({"id": bad_id}, root=root)


if __name__ == "__main__":
    unittest.main()
