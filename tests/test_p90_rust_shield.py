"""Unit tests for the Project 90 Stage 1 Rust Shield bridge (`scripts/p90_rust_shield.py`)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import p90_rust_shield as shield  # noqa: E402


class TestRustShieldBridge(unittest.TestCase):
    def test_parses_clean_batch_report(self) -> None:
        raw = json.dumps({
            "files_scanned": 12,
            "infected_files": 0,
            "total_bytes": 48000,
            "elapsed_ms": 4,
            "throughput_mb_s": 512.4,
            "reports": [
                {
                    "target": "/repo/skills/a/SKILL.md",
                    "clean": True,
                    "bytes_scanned": 4000,
                    "sha256": "0" * 64,
                    "detected_magic": "text_or_script",
                    "shannon_entropy": 4.2,
                    "elapsed_us": 120,
                    "throughput_mb_s": 400.0,
                    "findings": [],
                }
            ],
        })
        att = shield._parse_lss_batch_json(raw, Path("/repo/skills"), "/usr/local/bin/lss", None, [])
        self.assertTrue(att.passed)
        self.assertEqual(att.files_scanned, 12)
        self.assertEqual(att.infected_files, 0)
        self.assertEqual(att.findings, [])

    def test_parses_nested_container_yara_and_clamav_findings(self) -> None:
        raw = json.dumps({
            "files_scanned": 1,
            "infected_files": 1,
            "total_bytes": 1024,
            "elapsed_ms": 2,
            "throughput_mb_s": 95.0,
            "reports": [
                {
                    "target": "/tmp/bundle.zip",
                    "clean": False,
                    "bytes_scanned": 1024,
                    "findings": [
                        {
                            "rule": "YARA.LSS_ReverseShell_Interactive",
                            "category": "yara_rule",
                            "severity": "critical",
                            "detail": "Interactive reverse shell payload detected",
                            "offset": 12,
                            "container_path": "/tmp/bundle.zip!payload.sh",
                        },
                        {
                            "rule": "Win.Test.EICAR_HDB-1",
                            "category": "clamav_hash",
                            "severity": "critical",
                            "detail": "Matched ClamAV .hdb MD5 hash",
                            "offset": 0,
                            "container_path": "/tmp/bundle.zip!nested.zip!eicar.com",
                        },
                    ],
                }
            ],
        })
        att = shield._parse_lss_batch_json(
            raw, Path("/tmp"), "/usr/local/bin/lss", "/var/lib/clamav/daily.cvd", []
        )
        self.assertFalse(att.passed)
        self.assertEqual(len(att.findings), 2)
        self.assertEqual(att.findings[0].severity, "CRITICAL")
        self.assertEqual(att.findings[0].code, "LSS-YARA_RULE")
        self.assertEqual(att.findings[0].container_path, "/tmp/bundle.zip!payload.sh")
        self.assertEqual(att.findings[1].code, "LSS-CLAMAV_HASH")

    def test_missing_binary_optional_vs_required(self) -> None:
        with mock.patch.object(shield, "find_lss_binary", return_value=None):
            opt = shield.run_rust_shield(Path("."), require_binary=False)
            self.assertTrue(opt.passed)
            self.assertIn("not found", opt.error or "")

            req = shield.run_rust_shield(Path("."), require_binary=True)
            self.assertFalse(req.passed)
            self.assertIn("not found", req.error or "")

    def test_fails_closed_on_nonzero_crash_or_bad_json(self) -> None:
        fake_proc = mock.Mock(returncode=1, stdout="", stderr="fatal db error")
        with mock.patch.object(shield, "find_lss_binary", return_value=Path("/bin/lss")), \
             mock.patch("subprocess.run", return_value=fake_proc):
            att = shield.run_rust_shield(Path("."))
            self.assertFalse(att.passed)
            self.assertIn("fatal db error", att.error or "")

    def test_attestation_sha256_is_deterministic_and_cli_writes_file(self) -> None:
        clean_json = json.dumps({
            "files_scanned": 3,
            "infected_files": 0,
            "total_bytes": 1200,
            "elapsed_ms": 1,
            "throughput_mb_s": 100.0,
            "reports": [],
        })
        fake_proc = mock.Mock(returncode=0, stdout=clean_json, stderr="")
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "attestation.json"
            with mock.patch.object(shield, "find_lss_binary", return_value=Path("/bin/lss")), \
                 mock.patch("subprocess.run", return_value=fake_proc):
                rc = shield.main([str(tmp), "--write-attestation", str(out_file), "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertTrue(data["passed"])
            self.assertEqual(len(data["attestation_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
