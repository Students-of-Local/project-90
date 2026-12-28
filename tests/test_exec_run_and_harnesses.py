"""Unit tests for `p90 run` failure respondability, `p90_run` MCP (OMP/OpenCode/Pi), media ASCII/GIF, and Smoothstone CAD."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from p90.backends import ChatResponse
from p90.cad import build_with_smoothstone
from p90.exec_run import (
    EXIT_BACKEND_UNAVAILABLE,
    EXIT_NEEDS_CLARIFICATION,
    EXIT_OK,
    EXIT_REFUSED,
    EXIT_VERIFICATION_FAILED,
    execute_skill_run,
    format_run_outcome,
)
from p90.mcp_server import TOOLS, call_tool, handle_message
from p90.media import render_ascii_gif, render_portrait_ascii_svg


class _FakeBackend:
    def __init__(self, replies: list[str] | Exception) -> None:
        self._replies = replies
        self._idx = 0

    def chat(self, **kwargs) -> ChatResponse:
        if isinstance(self._replies, Exception):
            raise self._replies
        text = self._replies[min(self._idx, len(self._replies) - 1)]
        self._idx += 1
        return ChatResponse(content=text, thinking="", latency_ms=12.5, tokens_in=20, tokens_out=40, tok_per_sec=160.0)


def _write_mini_skill_repo(root: Path) -> None:
    # 1. Griller skill
    gdir = root / "skills" / "brief-clarifier-griller"
    (gdir / "scripts").mkdir(parents=True, exist_ok=True)
    (gdir / "evals").mkdir(parents=True, exist_ok=True)
    (gdir / "manifest.json").write_text(
        json.dumps(
            {
                "id": "brief-clarifier-griller",
                "title": "Griller",
                "domain": "ops",
                "version": "1.0.0",
                "max_params_b": 3.0,
                "max_attempts": 2,
                "bare_prompt": "Check brief.",
                "checker": "scripts/check.py",
                "runtime_reads_input": False,
            }
        ),
        encoding="utf-8",
    )
    (gdir / "SKILL.md").write_text("# Griller\nReturn JSON.\n", encoding="utf-8")
    (gdir / "scripts" / "check.py").write_text(
        "import argparse, json, sys\n"
        "from pathlib import Path\n"
        "ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
        "args = ap.parse_args()\n"
        "try:\n"
        "    obj = json.loads(Path(args.output).read_text(encoding='utf-8'))\n"
        "except ValueError:\n"
        "    print('FIX: invalid JSON'); sys.exit(1)\n"
        "if obj.get('status') not in ('ready', 'needs_clarification'):\n"
        "    print('FIX: bad status'); sys.exit(1)\n"
        "print('PASS')\n",
        encoding="utf-8",
    )
    (gdir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"x","expected":{"status":"ready"}}\n', encoding="utf-8")
    (gdir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"y","expected":{"status":"ready"}}\n', encoding="utf-8")

    # 2. Sample deliverable skill (supports ok, refused, and verification_failed)
    sdir = root / "skills" / "demo-doc-studio"
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    (sdir / "manifest.json").write_text(
        json.dumps(
            {
                "id": "demo-doc-studio",
                "title": "Demo Doc Studio",
                "domain": "docs",
                "version": "1.0.0",
                "max_params_b": 3.0,
                "max_attempts": 2,
                "bare_prompt": "Write doc.",
                "checker": "scripts/check.py",
                "runtime_reads_input": False,
                "materialized_outputs": ["markdown", "html"],
            }
        ),
        encoding="utf-8",
    )
    (sdir / "SKILL.md").write_text("# Demo Doc\nReturn JSON with markdown.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(
        "import argparse, json, sys\n"
        "from pathlib import Path\n"
        "ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
        "args = ap.parse_args()\n"
        "try:\n"
        "    obj = json.loads(Path(args.output).read_text(encoding='utf-8'))\n"
        "except ValueError:\n"
        "    print('FIX: output must be valid JSON'); sys.exit(1)\n"
        "if obj.get('status') == 'refused':\n"
        "    print('PASS'); sys.exit(0)\n"
        "if not isinstance(obj.get('markdown'), str) or not obj['markdown'].strip():\n"
        "    print('FIX: missing non-empty markdown field'); sys.exit(1)\n"
        "print('PASS')\n",
        encoding="utf-8",
    )
    (sdir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"x","expected":{"markdown":"# Ok"}}\n', encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"y","expected":{"markdown":"# Ok"}}\n', encoding="utf-8")


class TestExecRunAndHarnesses(unittest.TestCase):
    def test_run_grill_needs_clarification_writes_zero_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_skill_repo(root)
            out_dir = root / "out"
            griller_reply = json.dumps(
                {
                    "status": "needs_clarification",
                    "missing_fields": ["date", "location"],
                    "questions": ["What date is the event?", "Where is the event located?"],
                }
            )
            outcome = execute_skill_run(
                "demo-doc-studio",
                "Make a flyer for our picnic",
                out_dir=out_dir,
                grill=True,
                root=root,
                backend=_FakeBackend([griller_reply]),
            )
            self.assertFalse(outcome["ok"])
            self.assertEqual(outcome["status"], "needs_clarification")
            self.assertEqual(outcome["exit_code"], EXIT_NEEDS_CLARIFICATION)
            self.assertEqual(len(outcome["questions"]), 2)
            self.assertEqual(outcome["written_files"], [])
            self.assertFalse(out_dir.exists())
            self.assertIn("What date is the event?", format_run_outcome(outcome))

    def test_run_success_materializes_verified_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_skill_repo(root)
            out_dir = root / "out"
            reply = json.dumps({"markdown": "# Verified Release\nAll checks green.", "html": "<h1>Verified</h1>"})
            outcome = execute_skill_run(
                "demo-doc-studio",
                "Write release note",
                out_dir=out_dir,
                root=root,
                backend=_FakeBackend([reply]),
            )
            self.assertTrue(outcome["ok"])
            self.assertEqual(outcome["status"], "ok")
            self.assertEqual(outcome["exit_code"], EXIT_OK)
            self.assertTrue((out_dir / "document.md").is_file())
            self.assertTrue((out_dir / "document.html").is_file())

    def test_run_verification_failure_writes_no_deliverables_and_reports_fix_reasons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_skill_repo(root)
            out_dir = root / "out"
            bad_reply = json.dumps({"markdown": ""})
            outcome = execute_skill_run(
                "demo-doc-studio",
                "Write release note",
                out_dir=out_dir,
                root=root,
                backend=_FakeBackend([bad_reply, bad_reply]),
            )
            self.assertFalse(outcome["ok"])
            self.assertEqual(outcome["status"], "verification_failed")
            self.assertEqual(outcome["exit_code"], EXIT_VERIFICATION_FAILED)
            self.assertEqual(outcome["written_files"], [])
            self.assertFalse((out_dir / "document.md").exists())
            self.assertTrue((out_dir / "failed_attempt.json").is_file())
            self.assertTrue(any("FIX:" in r for r in outcome["fix_reasons"]))
            self.assertTrue(outcome["next_steps"])

    def test_run_refused_and_backend_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_skill_repo(root)
            out_dir = root / "out_ref"
            ref_reply = json.dumps({"status": "refused", "reason": "Source scan is unreadable."})
            ref_out = execute_skill_run(
                "demo-doc-studio",
                "Transcribe blank scan",
                out_dir=out_dir,
                root=root,
                backend=_FakeBackend([ref_reply]),
            )
            self.assertEqual(ref_out["status"], "refused")
            self.assertEqual(ref_out["exit_code"], EXIT_REFUSED)
            self.assertIn("unreadable", ref_out["refusal_reason"])
            self.assertFalse(out_dir.exists())

            down_out = execute_skill_run(
                "demo-doc-studio",
                "Write release note",
                out_dir=root / "out_down",
                root=root,
                backend=_FakeBackend(ConnectionRefusedError("connection refused")),
            )
            self.assertEqual(down_out["status"], "backend_unavailable")
            self.assertEqual(down_out["exit_code"], EXIT_BACKEND_UNAVAILABLE)
            self.assertTrue(down_out["next_steps"])

    def test_mcp_exposes_p90_run_for_omp_opencode_pi(self) -> None:
        names = {t["name"] for t in TOOLS}
        self.assertIn("p90_run", names)
        resp = handle_message({"jsonrpc": "2.0", "id": 7, "method": "tools/list"})
        assert resp is not None
        self.assertIn("p90_run", {t["name"] for t in resp["result"]["tools"]})
        bad = call_tool("p90_run", {"skill": "", "prompt": "hi", "out_dir": ""})
        self.assertTrue(bad["isError"])

    def test_portrait_ascii_and_gif_zero_filler(self) -> None:
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_path = root / "portrait.png"
            im = Image.new("RGB", (64, 80), (15, 15, 15))
            for y in range(16, 64):
                for x in range(18, 46):
                    im.putpixel((x, y), (210, 200, 185))
            im.save(img_path)

            svg = render_portrait_ascii_svg(img_path, title="TEST SUBJECT", subtitle="")
            self.assertIn("<svg", svg)
            self.assertIn("TEST SUBJECT", svg)
            self.assertNotIn("ARCHIVE EDITION", svg)

            gif_path = render_ascii_gif(img_path, root / "out.gif", title="TEST SUBJECT", frames_count=4)
            self.assertTrue(gif_path.is_file())
            self.assertGreater(gif_path.stat().st_size, 500)

    def test_smoothstone_cad_bridge_missing_binary_and_unsafe_names_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(FileNotFoundError):
                    build_with_smoothstone({"recipe": "wall_bracket", "params": {"width_mm": 60}}, Path(tmp))
            with mock.patch("shutil.which", return_value="/usr/bin/true"):
                with self.assertRaises(ValueError):
                    build_with_smoothstone({"recipe": "--help", "params": {"w": 60}}, Path(tmp))
                with self.assertRaises(ValueError):
                    build_with_smoothstone({"recipe": "box", "params": {"--evil": 60}}, Path(tmp))

    def test_write_zip_parts_refuses_media_outside_allowed_roots(self) -> None:
        from p90.exec_run import _write_zip_parts

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            allowed = root / "out"
            allowed.mkdir()
            secret = root / "secret.txt"
            secret.write_text("do-not-exfiltrate", encoding="utf-8")
            with self.assertRaises(ValueError):
                _write_zip_parts(
                    {"[Content_Types].xml": "<Types/>"},
                    allowed / "deck.pptx",
                    {"ppt/media/img.png": str(secret)},
                    allowed_media_roots=(allowed,),
                )

    def test_direct_griller_run_returns_needs_clarification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = root / "skills" / "brief-clarifier-griller"
            (sdir / "scripts").mkdir(parents=True)
            (sdir / "evals").mkdir(parents=True)
            (sdir / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "brief-clarifier-griller",
                        "title": "Griller",
                        "domain": "workflow",
                        "version": "1.0.0",
                        "scope": "Grill missing details",
                        "max_params_b": 3.0,
                        "max_attempts": 2,
                        "runtime_reads_input": True,
                    }
                ),
                encoding="utf-8",
            )
            (sdir / "SKILL.md").write_text("# Griller\nAsk questions.\n", encoding="utf-8")
            (sdir / "scripts" / "check.py").write_text(
                "import argparse, json, sys\nfrom pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case'); ap.add_argument('--output')\n"
                "a = ap.parse_args(); json.loads(Path(a.output).read_text())\nprint('PASS')\n",
                encoding="utf-8",
            )
            (sdir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"x","expected":{"status":"ready"}}\n', encoding="utf-8")
            (sdir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"y","expected":{"status":"ready"}}\n', encoding="utf-8")
            payload = json.dumps({"status": "needs_clarification", "questions": ["What are the dimensions?"], "missing_fields": ["dimensions"]})
            out = execute_skill_run(
                "brief-clarifier-griller",
                "Make a bracket",
                out_dir=root / "out",
                root=root,
                backend=_FakeBackend([payload]),
            )
            self.assertFalse(out["ok"])
            self.assertEqual(out["status"], "needs_clarification")
            self.assertEqual(out["exit_code"], EXIT_NEEDS_CLARIFICATION)
            self.assertEqual(out["questions"], ["What are the dimensions?"])
            self.assertEqual(out["written_files"], [])

    def test_mcp_validation_ssrf_guard_and_missing_griller(self) -> None:
        from p90.media import download_user_photo_url, _is_public_domain

        # MCP p90_run rejects bool max_attempts, out-of-range max_attempts, and unknown keys
        self.assertTrue(call_tool("p90_run", {"skill": "x", "prompt": "y", "out_dir": "/tmp/z", "max_attempts": True})["isError"])
        self.assertTrue(call_tool("p90_run", {"skill": "x", "prompt": "y", "out_dir": "/tmp/z", "max_attempts": 99})["isError"])
        self.assertTrue(call_tool("p90_run", {"skill": "x", "prompt": "y", "out_dir": "/tmp/z", "unknown_arg": 1})["isError"])

        # SSRF guard rejects file:// and loopback/private hosts
        with tempfile.TemporaryDirectory() as tmp:
            for bad_url in ("file:///etc/passwd", "http://127.0.0.1/secret.png", "http://169.254.169.254/latest/meta-data"):
                with self.assertRaises(ValueError):
                    download_user_photo_url(bad_url, Path(tmp) / "out.png")

            # Public domain license filter rejects CC-BY, GFDL, copyrighted, and non-public
            self.assertTrue(_is_public_domain("Public domain", "pd-us"))
            self.assertTrue(_is_public_domain("CC0 1.0", "cc0"))
            self.assertFalse(_is_public_domain("CC BY-SA 4.0", "cc-by-sa-4.0"))
            self.assertFalse(_is_public_domain("Non-public domain", "copyrighted"))

            # Missing griller skill with grill=True returns skill_not_found (not backend_unavailable)
            root = Path(tmp) / "no_griller"
            _write_mini_skill_repo(root)
            import shutil
            shutil.rmtree(root / "skills" / "brief-clarifier-griller")
            out = execute_skill_run(
                "demo-doc-studio",
                "Write release note",
                out_dir=root / "out",
                grill=True,
                root=root,
                backend=_FakeBackend(['{"markdown":"# ok"}']),
            )
            self.assertEqual(out["status"], "skill_not_found")
            self.assertEqual(out["exit_code"], EXIT_VERIFICATION_FAILED)

    def test_r1_security_and_architecture_regressions(self) -> None:
        from p90.cad import _resolve_params, build_with_smoothstone
        from p90.exec_run import _write_zip_parts
        from p90.media import (
            _SafePhotoRedirectHandler,
            _assert_public_http_url,
            _is_public_domain,
            _read_bounded_image,
            render_poster_with_photo,
        )

        # 1. spec-standards-F1 / security-blast-F1: sibling file next to --image is REFUSED (no .parent widening)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_skill_repo(root)
            sdir = root / "skills" / "deck-skill"
            (sdir / "scripts").mkdir(parents=True)
            (sdir / "evals").mkdir(parents=True)
            (sdir / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "deck-skill",
                        "title": "Deck",
                        "domain": "docs",
                        "version": "1.0.0",
                        "max_params_b": 3.0,
                        "max_attempts": 1,
                        "bare_prompt": "Deck.",
                        "checker": "scripts/check.py",
                        "runtime_reads_input": False,
                        "materialized_outputs": ["pptx_ooxml_parts"],
                    }
                ),
                encoding="utf-8",
            )
            (sdir / "SKILL.md").write_text("# Deck\n", encoding="utf-8")
            (sdir / "scripts" / "check.py").write_text("import sys; print('PASS')\n", encoding="utf-8")
            (sdir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"x","expected":"x"}\n', encoding="utf-8")
            (sdir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"y","expected":"y"}\n', encoding="utf-8")

            user_dir = root / "user_home"
            user_dir.mkdir()
            photo = user_dir / "photo.png"
            # Minimal valid 1x1 RGB PNG (signature + IHDR + IDAT + IEND)
            import struct as _struct
            import zlib as _zlib

            def _png_chunk(tag: bytes, data: bytes) -> bytes:
                return _struct.pack(">I", len(data)) + tag + data + _struct.pack(">I", _zlib.crc32(tag + data) & 0xFFFFFFFF)

            photo.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _png_chunk(b"IHDR", _struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                + _png_chunk(b"IDAT", _zlib.compress(b"\x00\x80\x80\x80"))
                + _png_chunk(b"IEND", b"")
            )
            secret = user_dir / ".env"
            secret.write_text("SECRET=1", encoding="utf-8")

            out_dir = root / "out_leak"
            leak_reply = json.dumps(
                {
                    "pptx_ooxml_parts": {"[Content_Types].xml": "<Types/>"},
                    "pptx_media_paths": {"ppt/media/leak.bin": str(secret)},
                }
            )
            res = execute_skill_run(
                "deck-skill",
                "Build deck",
                out_dir=out_dir,
                images=[str(photo)],
                root=root,
                backend=_FakeBackend([leak_reply]),
            )
            # 2. spec-standards-F2 / security-blast-F2: returns structured failure, leaves NO deck.pptx or result.json
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "verification_failed")
            self.assertEqual(res["exit_code"], EXIT_VERIFICATION_FAILED)
            self.assertEqual(res["written_files"], [])
            self.assertFalse((out_dir / "deck.pptx").exists())
            self.assertFalse((out_dir / "result.json").exists())

            # Atomic zip: failed _write_zip_parts leaves zero partial archive on disk
            atomic_dst = out_dir / "atomic.pptx"
            with self.assertRaises(ValueError):
                _write_zip_parts(
                    {"[Content_Types].xml": "<Types/>"},
                    atomic_dst,
                    {"ppt/media/x.png": str(secret)},
                    allowed_media_roots=(out_dir,),
                    allowed_media_files=frozenset({photo.resolve()}),
                )
            self.assertFalse(atomic_dst.exists())

            # Exact validated --image file IS allowed when requested
            ok_reply = json.dumps(
                {
                    "pptx_ooxml_parts": {"[Content_Types].xml": "<Types/>"},
                    "pptx_media_paths": {"ppt/media/ok.png": str(photo)},
                }
            )
            res_ok = execute_skill_run(
                "deck-skill",
                "Build deck",
                out_dir=root / "out_ok",
                images=[str(photo)],
                root=root,
                backend=_FakeBackend([ok_reply]),
            )
            self.assertTrue(res_ok["ok"])
            self.assertTrue((root / "out_ok" / "deck.pptx").is_file())

            # 3. architect-F1: untrusted stone_commands and undeclared artifact keys are NEVER written
            inj_reply = json.dumps(
                {
                    "markdown": "# Safe Doc",
                    "stone_commands": ["stone new box; touch /tmp/pwned"],
                    "edge_config": "evil.com { reverse_proxy 127.0.0.1 }",
                }
            )
            out_inj = root / "out_inj"
            res_inj = execute_skill_run(
                "demo-doc-studio",
                "Write doc",
                out_dir=out_inj,
                root=root,
                backend=_FakeBackend([inj_reply]),
            )
            self.assertTrue(res_inj["ok"])
            self.assertTrue((out_inj / "document.md").is_file())
            self.assertFalse((out_inj / "smoothstone_commands.sh").exists())
            self.assertFalse((out_inj / "Caddyfile").exists())

            # 4. architect-F2 & F4: invalid image fails BEFORE griller; non-list/string questions normalized cleanly
            res_bad_img = execute_skill_run(
                "demo-doc-studio",
                "Inspect",
                out_dir=root / "out_badimg",
                images=[str(root / "missing.png")],
                grill=True,
                root=root,
                backend=_FakeBackend(AssertionError("backend must not be called on invalid image")),
            )
            self.assertEqual(res_bad_img["status"], "invalid_input")
            self.assertEqual(res_bad_img["exit_code"], EXIT_VERIFICATION_FAILED)

            res_str_q = execute_skill_run(
                "demo-doc-studio",
                "Write",
                out_dir=root / "out_strq",
                root=root,
                backend=_FakeBackend([json.dumps({"status": "needs_clarification", "markdown": "x", "questions": "What date?"})]),
            )
            self.assertEqual(res_str_q["status"], "needs_clarification")
            self.assertEqual(res_str_q["questions"], ["What date?"])

            # Negative/zero max_attempts fails explicitly with invalid_input
            res_neg = execute_skill_run("demo-doc-studio", "x", out_dir=root / "out_neg", max_attempts=-1, root=root, backend=_FakeBackend([]))
            self.assertEqual(res_neg["status"], "invalid_input")

            # 5. spec-standards-F3 / security-blast-F4 & F5: RFC 6598 100.64.0.1, NAT64, IPv4-mapped, negated PD strings
            for bad_ssrf in (
                "http://100.64.0.1/secret.png",
                "http://100.100.100.200/latest/meta-data",
                "http://[64:ff9b::127.0.0.1]/img.png",
                "http://[::ffff:127.0.0.1]/img.png",
            ):
                with self.assertRaises(ValueError):
                    _assert_public_http_url(bad_ssrf)
            self.assertFalse(_is_public_domain("Not in the public domain", ""))
            self.assertFalse(_is_public_domain("Non-PD", ""))
            self.assertTrue(_is_public_domain("Public domain", "pd-us-gov"))

            # Redirect handler rejects redirect to private/CGNAT IP
            import urllib.request
            rh = _SafePhotoRedirectHandler({})
            with self.assertRaises(ValueError):
                rh.redirect_request(urllib.request.Request("https://example.com/a.png"), None, 302, "Found", {}, "http://100.64.0.1/x.png")

            # _read_bounded_image rejects non-image payloads
            import io
            with self.assertRaises(RuntimeError):
                _read_bounded_image(io.BytesIO(b"<html>not an image</html>" * 20), "test")

            # Flat title poster spec uses top-level title consistently
            svg_flat = render_poster_with_photo({"title": "OAK ARCHIVE", "workflow": "photo_matted"})
            self.assertIn("OAK ARCHIVE", svg_flat)

            # 6. cad.py: ../../etc/passwd never invokes subprocess before raising ValueError; valid alias mapping works
            with mock.patch("shutil.which", return_value="/usr/bin/stone"), mock.patch("subprocess.run", side_effect=AssertionError("must not run stone show on unsafe recipe")):
                with self.assertRaises(ValueError):
                    build_with_smoothstone({"recipe": "../../etc/passwd", "width_mm": 60}, root / "cad_bad")

            import subprocess as _sp
            with mock.patch("subprocess.run", return_value=_sp.CompletedProcess(["stone"], 0, "outer_w = 50\nwall_t = 2.0\n", "")):
                rec_name, mapped, _ = _resolve_params({"recipe": "box", "width_mm": 80, "wall_mm": 2.4}, "/usr/bin/stone")
            self.assertEqual(rec_name, "box")
            self.assertEqual(mapped, {"outer_w": 80, "wall_t": 2.4})

            # 7. MCP p90_run schema omits hardcoded 8090 default on base_url so ollama routes to 11434
            p90_run_tool = next(t for t in TOOLS if t["name"] == "p90_run")
            self.assertNotIn("default", p90_run_tool["inputSchema"]["properties"]["base_url"])
            seen_kwargs: dict[str, object] = {}
            def _fake_exec(*a, **kw):
                seen_kwargs.update(kw)
                return {"ok": True, "status": "ok", "exit_code": 0, "written_files": []}
            with mock.patch("p90.exec_run.execute_skill_run", side_effect=_fake_exec):
                ok_mcp = call_tool("p90_run", {"skill": "demo-doc-studio", "prompt": "hi", "out_dir": str(root / "m"), "backend": "ollama"})
            self.assertFalse(ok_mcp["isError"])
            self.assertEqual(seen_kwargs["base_url"], "http://127.0.0.1:11434")

    def test_r2_mcp_base_url_loopback_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mini_skill_repo(root)
            for bad_url in (
                "https://attacker.example/v1",
                "http://169.254.169.254/latest/meta-data",
                "http://user:topsecret99@127.0.0.1:8090",
                "ftp://127.0.0.1:8090",
            ):
                with mock.patch("p90.exec_run.execute_skill_run", side_effect=AssertionError("must not call backend")):
                    rej = call_tool("p90_run", {"skill": "demo-doc-studio", "prompt": "hi", "out_dir": str(root / "m"), "base_url": bad_url})
                self.assertTrue(rej["isError"], f"expected rejection for {bad_url}")
                self.assertNotIn("topsecret99", rej["content"][0]["text"])
            bad_direct = execute_skill_run("demo-doc-studio", "hi", out_dir=root / "m2", base_url="http://u:pw@127.0.0.1:8090", root=root)
            self.assertEqual(bad_direct["status"], "invalid_input")
            self.assertNotIn("pw", json.dumps(bad_direct))


if __name__ == "__main__":
    unittest.main()
