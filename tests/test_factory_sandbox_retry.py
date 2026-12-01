"""The sandbox's task margin and its one retry when bubblewrap starts no child (issue #131).

A stand-in for bubblewrap writes the same status lines, so these run on hosts without it.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90.factory import sandbox
from p90.factory.queue import QueueError

# argv: mode, "--json-status-fd", fd, program... ; "fail" starts no child, the way a failed bubblewrap does.
# "nopid1" reports a child, then exits 1 before the program runs, the way bubblewrap's "Can't fork for pid 1"
# does; "killed" runs the program, then dies by SIGKILL before reporting its exit.
FAKE_BWRAP = """import json, os, signal, subprocess, sys
mode, fd, program = sys.argv[1], int(sys.argv[3]), sys.argv[4:]
if mode == "fail":
    sys.exit(1)
os.write(fd, b'{"child-pid": 2}\\n')
if mode == "nopid1":
    sys.exit(1)
code = subprocess.call(program)
if mode == "killed":
    os.kill(os.getpid(), signal.SIGKILL)
os.write(fd, json.dumps({"exit-code": code}).encode() + b"\\n")
sys.exit(code)
"""


def fake_bwrap(*modes: str) -> mock.Mock:
    """A bwrap_argv stand-in: each call starts the fake in the next mode."""
    return mock.Mock(side_effect=[[sys.executable, "-I", "-c", FAKE_BWRAP, mode] for mode in modes])


class TaskMargin(unittest.TestCase):
    def test_limits_leave_512_spare_tasks(self) -> None:
        with mock.patch.object(sandbox, "user_tasks", return_value=1900):
            self.assertIn("--nproc=2412", sandbox.limits())


class SandboxRetry(unittest.TestCase):
    def setUp(self) -> None:
        for patcher in (mock.patch.object(sandbox, "sandbox_available", return_value=True),
                        mock.patch.object(sandbox, "limits", return_value=[])):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_py(self, code: str) -> subprocess.CompletedProcess:
        return sandbox.sandbox_run([sys.executable, "-I", "-c", code], {}, 30)

    def test_no_child_then_a_child_returns_the_second_run_with_one_warning(self) -> None:
        argv = fake_bwrap("fail", "start")
        with mock.patch.object(sandbox, "bwrap_argv", argv), mock.patch.object(sandbox, "limits", return_value=[]) as counted, \
                self.assertLogs("p90.factory", "WARNING") as logs:
            done = self.run_py("print('ran')")
        self.assertEqual((done.returncode, done.stdout), (0, b"ran\n"))
        self.assertEqual((argv.call_count, counted.call_count), (2, 2))  # a fresh task count for the second try
        self.assertEqual(logs.output, ["WARNING:p90.factory:sandbox: bubblewrap started no child; trying once more"])

    def test_no_child_twice_is_no_sandbox(self) -> None:
        argv = fake_bwrap("fail", "fail")
        with mock.patch.object(sandbox, "bwrap_argv", argv), self.assertLogs("p90.factory", "WARNING"), \
                self.assertRaisesRegex(QueueError, "^no sandbox$"):
            self.run_py("print('ran')")
        self.assertEqual(argv.call_count, 2)

    def test_a_child_that_started_and_failed_is_returned_not_retried(self) -> None:
        argv = fake_bwrap("start", "start")
        with mock.patch.object(sandbox, "bwrap_argv", argv), self.assertNoLogs("p90.factory", "WARNING"):
            done = self.run_py("import sys; print('once'); sys.exit(7)")
        self.assertEqual((done.returncode, done.stdout), (7, b"once\n"))
        self.assertEqual(argv.call_count, 1)

    def test_a_child_that_never_ran_the_program_is_tried_once_more(self) -> None:
        argv = fake_bwrap("nopid1", "start")
        with mock.patch.object(sandbox, "bwrap_argv", argv), self.assertLogs("p90.factory", "WARNING") as logs:
            done = self.run_py("print('ran')")
        self.assertEqual((done.returncode, done.stdout, argv.call_count), (0, b"ran\n", 2))
        self.assertEqual(logs.output, ["WARNING:p90.factory:sandbox: bubblewrap started no program; trying once more"])

    def test_a_bubblewrap_killed_after_the_program_ran_is_no_sandbox_not_retried(self) -> None:
        argv = fake_bwrap("killed", "start")
        with tempfile.TemporaryDirectory() as tmp:
            mark = Path(tmp) / "runs"
            with mock.patch.object(sandbox, "bwrap_argv", argv), self.assertNoLogs("p90.factory", "WARNING"), \
                    self.assertRaisesRegex(QueueError, "^no sandbox$"):
                self.run_py(f"open({str(mark)!r}, 'a').write('x')")
            self.assertEqual((mark.read_text(), argv.call_count), ("x", 1))

    def test_a_popen_oserror_then_a_start_returns_the_start(self) -> None:
        real, calls = subprocess.Popen, []

        def popen(*args, **kwargs):
            calls.append(args)
            if len(calls) == 1:
                raise OSError("no such file")
            return real(*args, **kwargs)

        with mock.patch.object(sandbox, "bwrap_argv", fake_bwrap("start", "start")), \
                mock.patch.object(sandbox.subprocess, "Popen", popen), self.assertLogs("p90.factory", "WARNING") as logs:
            done = self.run_py("print('ran')")
        self.assertEqual((done.returncode, done.stdout, len(calls)), (0, b"ran\n", 2))
        self.assertEqual(logs.output, ["WARNING:p90.factory:sandbox: bubblewrap did not start; trying once more"])


if __name__ == "__main__":
    unittest.main()
