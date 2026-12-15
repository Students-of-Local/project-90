import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from p90 import security
from scripts import verify_ci


class ScanSessionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "clean.py"
        self.file.write_bytes(b"answer = 42\n")

    def test_reread_and_compare_bytes_even_when_metadata_matches(self):
        old = self.file.stat()
        with security.scan_session() as session:
            report = security.scan_path(self.root)
            self.assertTrue(report.passed)
            self.assertEqual(security.scan_path(self.root), report)
            self.assertEqual(session.hits, 1)
            # Same name, length, inode and mtime. The second version fails syntax validation.
            self.file.write_bytes(b"answer = 4(\n")
            os.utime(self.file, ns=(old.st_atime_ns, old.st_mtime_ns))
            self.assertEqual(self.file.stat().st_size, old.st_size)
            for _ in range(2):
                changed = security.scan_path(self.root)
                self.assertFalse(changed.passed)
                self.assertEqual(changed.findings[0].code, "PY-SYNTAX")
            self.assertEqual(session.hits, 1)
        self.assertFalse(session.files)
        self.assertEqual(security.scan_path(self.root), changed)

    def test_bad_first_read_cannot_populate_the_session(self):
        self.file.write_bytes(b"answer = 4(\n")
        with security.scan_session() as session:
            for _ in range(2):
                report = security.scan_path(self.root)
                self.assertFalse(report.passed)
                self.assertEqual(report.findings[0].code, "PY-SYNTAX")
            self.assertEqual(session.hits, 0)
            self.assertFalse(session.files)

    def test_cache_does_not_cross_names_scopes_or_bypass_directory_caps(self):
        with security.scan_session() as outer:
            security.scan_path(self.root)
            with security.scan_session() as inner:
                security.scan_path(self.root)
                self.assertEqual(inner.hits, 0)
            (self.root / "other.py").write_bytes(self.file.read_bytes())
            with patch.object(security, "MAX_TOTAL_BYTES", self.file.stat().st_size):
                report = security.scan_path(self.root)
            self.assertFalse(report.passed)
            self.assertEqual(report.findings[0].code, "DIR-SIZE-CAP")
            self.assertEqual(outer.hits, 1)
            (self.root / "copy.py").symlink_to(self.file)
            self.assertFalse(security.scan_path(self.root).passed)

    def test_exception_drops_all_state(self):
        with self.assertRaisesRegex(RuntimeError, "aborted"):
            with security.scan_session() as session:
                security.scan_path(self.root)
                raise RuntimeError("aborted")
        self.assertFalse(session.files)
        self.assertIsNone(security._clean_files.get())

    def test_every_command_failure_stops_the_job_and_scoreboard_is_byte_exact(self):
        (self.root / "docs").mkdir()
        board = self.root / "docs/SCOREBOARD.md"
        commands = [["verify"], ["certify", "conventional-commit"], ["certify", "invoice-extract"],
                    ["scoreboard"], ["build-site", "--out-dir", str(self.root / "site")]]
        for failure in range(8):
            with self.subTest(failure=failure):
                calls = []
                board.write_bytes({5: b"ok\r\n", 7: b"\xff"}.get(failure, b"ok\n"))

                def invoke(args):
                    self.assertIsNotNone(security._clean_files.get())
                    calls.append(args)
                    if args == ["scoreboard"]:
                        print("scoreboard error" if failure == 3 else "ok")
                    return 7 if len(calls) - 1 == failure else 0

                with patch.object(verify_ci, "cli", invoke), patch.object(verify_ci, "repo_root", return_value=self.root), \
                     redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
                    code = verify_ci.verify(self.root / "site")
                self.assertIsNone(security._clean_files.get())
                if failure == 3:
                    self.assertIn("scoreboard error", err.getvalue())
                self.assertEqual(code, 7 if failure < 5 else int(failure in (5, 7)))
                self.assertEqual(calls, commands[:4 if failure in (5, 7) else failure + 1])
