import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from p90 import schema, security
from scripts import verify_ci


def _scan_dir_for_parallel_test(path: Path) -> tuple[str, bool, int]:
    rep = security.scan_path(path, strict=True)
    return path.name, rep.passed, rep.files_scanned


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

    def test_session_stores_sha256_digests_instead_of_raw_bytes(self):
        with security.scan_session() as session:
            report = security.scan_path(self.root)
            self.assertTrue(report.passed)
            self.assertEqual(len(session.files), 1)
            digest = next(iter(session.files.values()))
            self.assertEqual(len(digest), 32)
            self.assertEqual(session.size, 32)

    def test_parallel_skill_map_preserves_order_and_propagates_session_state(self):
        dirs = []
        for idx in range(6):
            sdir = self.root / f"skill-{idx:02d}"
            sdir.mkdir()
            (sdir / "check.py").write_text(f"value = {idx}\n", encoding="utf-8")
            dirs.append(sdir)
        with patch.dict(os.environ, {"P90_SCAN_WORKERS": "2"}), security.scan_session() as session:
            first = security.parallel_skill_map(dirs, _scan_dir_for_parallel_test, min_items=2)
            self.assertEqual([name for name, _, _ in first], [d.name for d in dirs])
            self.assertTrue(all(passed and count == 1 for _, passed, count in first))
            self.assertEqual(len(session.files), len(dirs))
            self.assertEqual(session.hits, 0)
            second = security.parallel_skill_map(dirs, _scan_dir_for_parallel_test, min_items=2)
            self.assertEqual(second, first)
            self.assertEqual(session.hits, len(dirs))
        with patch.dict(os.environ, {"P90_SCAN_WORKERS": "1"}):
            sequential = security.parallel_skill_map(dirs, _scan_dir_for_parallel_test, min_items=2)
        self.assertEqual(sequential, first)

    def test_json_depth_fast_path_rejects_excessive_nesting(self):
        ok_nested = "[" * schema._MAX_CANON_DEPTH + "1" + "]" * schema._MAX_CANON_DEPTH
        self.assertEqual(schema.parse_strict_json(ok_nested)[0], True)
        too_deep = "[" * (schema._MAX_CANON_DEPTH + 1) + "1" + "]" * (schema._MAX_CANON_DEPTH + 1)
        self.assertEqual(schema.parse_strict_json(too_deep), (False, None))
