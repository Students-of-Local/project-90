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


if __name__ == "__main__":
    unittest.main()
