"""The factory daemon: pause switch, start paused, disk floor, memory guard, SIGTERM, unit file (A4)."""
from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from p90.cli import main
from p90.factory import daemon as d
from p90.factory.credits import CreditsEmitter
from p90.factory.ledger import STATE_ENV, Ledger
from p90.factory.queue import WebhookProgress
from tests.test_factory_queue import QueueHarness, grade, write_cases

PLANTED = "fixture-daemon-value-0123456789"
URL = "https://hooks.example.invalid/alert/token-in-path"
UNIT = Path(__file__).resolve().parents[1] / "deploy" / "systemd" / "p90-factory.service"


class FakeQueue:
    def __init__(self, root: Path) -> None:
        self.directory, self.repo = root / "state", root
        self.ledger = Ledger(self.directory, secrets=[PLANTED])
        self.events: list[str] = []
        self.runs = 0

    def _emit_queue(self, status: str, until) -> None:
        self.events.append(status)

    def run(self, runner, *, sleep) -> list:
        self.runs += 1
        return []


class DaemonCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.queue = FakeQueue(self.root)
        self.posts: list[tuple] = []
        self.free_gb = 100.0

    def daemon(self, env: dict | None = None, **kw) -> d.Daemon:
        kw.setdefault("post", lambda *call: self.posts.append(call))
        disk = lambda path: SimpleNamespace(free=self.free_gb * d.GB)  # noqa: E731
        return d.Daemon(self.queue, None, env=env or {}, disk_usage=disk, meminfo=self.root / "no-meminfo", **kw)

    def paused(self) -> str | None:
        return d.paused_line(self.queue.directory)

    def test_case2_and_3_paused_polls_every_30s_announces_once_then_runs_when_removed(self) -> None:
        d.pause(self.queue.directory, "maintenance", str)
        daemon = self.daemon()
        self.assertEqual([daemon.step() for _ in range(3)], [30, 30, 30])
        self.assertEqual((self.queue.runs, self.queue.events), (0, ["paused"]))
        self.assertTrue(d.unpause(self.queue.directory))
        self.assertEqual((daemon.step(), self.queue.runs), (300, 1))

    def test_case4_start_paused_on_a_fresh_state_dir(self) -> None:
        d.start_paused(self.queue.directory, str)
        self.assertRegex(self.paused(), r"^paused: installed since \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertTrue((self.queue.directory / "factory" / "STARTED").exists())

    def test_case5_start_paused_after_the_first_boot_keeps_the_operator_choice(self) -> None:
        d.start_paused(self.queue.directory, str)
        d.unpause(self.queue.directory)
        d.start_paused(self.queue.directory, str)
        self.assertIsNone(self.paused())

    def test_case6_low_disk_pauses_and_posts_one_alert(self) -> None:
        self.free_gb = 19.0
        with mock.patch("p90.factory.daemon._OPENER") as opener:
            daemon = self.daemon({d.DISK_ENV: "20", d.ALERT_ENV: URL}, post=d.post_alert)
            with self.assertLogs("p90.factory") as logs:
                self.assertEqual([daemon.step(), daemon.step()], [30, 30])
        self.assertEqual(self.paused().split(" since ")[0], "paused: disk: 19.0 GB free, floor 20 GB")
        self.assertEqual((self.queue.runs, self.queue.events, opener.open.call_count), (0, ["paused"], 1))
        request, = opener.open.call_args.args
        self.assertEqual((request.full_url, request.get_method(), opener.open.call_args.kwargs), (URL, "POST", {"timeout": 10}))
        self.assertEqual(request.data, b'{"title": "P90 factory paused", "body": "disk: 19.0 GB free, floor 20 GB"}')
        self.assertRegex(request.get_header("Idempotency-key"), r"^p90-disk-\d{4}-\d\d-\d\d-\d\d$")
        self.assertNotIn("token-in-path", "\n".join(logs.output))

    def test_case7_unset_alert_url_pauses_and_logs_without_posting(self) -> None:
        self.free_gb = 19.0
        with self.assertLogs("p90.factory") as logs:
            self.daemon({d.DISK_ENV: "20"}).step()
        self.assertIn("disk: 19.0 GB free", self.paused())
        self.assertEqual(self.posts, [])
        self.assertIn(f"alert not sent: {d.ALERT_ENV} is unset", "\n".join(logs.output))

    def test_case8_alert_timeout_still_pauses_and_keeps_polling(self) -> None:
        self.free_gb = 19.0

        def timeout(url, *rest):
            raise TimeoutError(f"timed out posting to {url}")

        daemon = self.daemon({d.DISK_ENV: "20", d.ALERT_ENV: URL}, post=timeout)
        with self.assertLogs("p90.factory") as logs:
            self.assertEqual([daemon.step(), daemon.step()], [30, 30])
        self.assertIsNotNone(self.paused())
        self.assertIn("alert not sent: TimeoutError", "\n".join(logs.output))
        self.assertNotIn("token-in-path", "\n".join(logs.output))

    def test_case9_low_memory_skips_the_pass_without_pausing(self) -> None:
        meminfo = self.root / "meminfo"
        meminfo.write_text("MemTotal: 33554432 kB\nMemAvailable: 2097152 kB\n")
        daemon = d.Daemon(self.queue, None, env={}, disk_usage=lambda p: SimpleNamespace(free=100 * d.GB), meminfo=meminfo)
        with self.assertLogs("p90.factory"):
            self.assertEqual(daemon.step(), 60)
        self.assertEqual((self.queue.runs, self.paused(), self.posts), (0, None, []))


class DaemonQueueCase(QueueHarness):
    def test_case1_a_pass_runs_the_queue_once_then_waits_300s(self) -> None:
        self.queue.add("f1")
        waits: list[float] = []
        daemon = d.Daemon(
            self.queue, write_cases, env={d.DISK_ENV: "0"}, meminfo=self.root / "none",
            wait=lambda seconds: waits.append(seconds) or True,
        )
        with mock.patch.object(self.queue, "run", wraps=self.queue.run) as run:
            daemon.serve()
        self.assertEqual((run.call_count, waits, self.family()["stage"]), (1, [300], "pr"))


class DaemonCliCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        os.environ[STATE_ENV] = str(self.state)
        patcher = mock.patch("p90.factory.queue.repo_root", return_value=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return main(["factory", *argv]), out.getvalue(), err.getvalue()

    def test_case10_sigterm_in_the_idle_wait_stops_cleanly_within_2s(self) -> None:
        os.environ.update({d.DISK_ENV: "0", d.MEMORY_ENV: "0"})
        self.run_cli("add", "f1")
        module = types.ModuleType("fake_daemon_runner")
        module.run, module.grade = write_cases, grade
        sent: list[float] = []

        def terminate() -> None:
            while not isinstance(getattr(signal.getsignal(signal.SIGTERM), "__self__", None), d.Daemon):
                time.sleep(0.01)
            while self.family()["status"] != "done":  # the pass is over, so this lands in the idle wait
                time.sleep(0.05)
            time.sleep(0.3)
            sent.append(time.monotonic())
            os.kill(os.getpid(), signal.SIGTERM)

        threading.Thread(target=terminate, daemon=True).start()
        with mock.patch.dict(sys.modules, {"fake_daemon_runner": module}), \
                mock.patch.object(CreditsEmitter, "stop", autospec=True, side_effect=CreditsEmitter.stop) as stop, \
                mock.patch.object(WebhookProgress, "flush", autospec=True, side_effect=WebhookProgress.flush) as flush:
            code, _, _ = self.run_cli("daemon", "--runner", "fake_daemon_runner:run", "--grader", "fake_daemon_runner:grade")
        self.assertEqual((code, stop.call_count, flush.call_count, self.family()["stage"]), (0, 1, 1, "pr"))
        self.assertLess(time.monotonic() - sent[0], 2)
        self.assertEqual(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)

    def test_case11_pause_then_status_prints_the_reason_first(self) -> None:
        self.assertEqual(self.run_cli("pause", "--reason", "x")[:2], (0, "paused\n"))
        code, out, _ = self.run_cli("status")
        self.assertRegex(out.splitlines()[0], r"^paused: x since \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.run_cli("unpause")[:2], (0, "unpaused\n"))
        self.assertNotIn("paused", self.run_cli("status")[1])

    def test_case12_unpause_when_not_paused(self) -> None:
        self.assertEqual(self.run_cli("unpause")[:2], (0, "not paused\n"))

    def test_case13_a_key_in_the_reason_is_stored_and_printed_redacted(self) -> None:
        os.environ["P90_CLAUDE_1_KEY"] = PLANTED
        self.run_cli("pause", "--reason", f"rotating {PLANTED}")
        stored = (Path(os.environ[STATE_ENV]) / "factory" / "PAUSED").read_text()
        _, out, _ = self.run_cli("status")
        self.assertEqual((PLANTED in stored + out, out.splitlines()[0].startswith("paused: rotating [REDACTED] since")), (False, True))


class UnitFileCase(unittest.TestCase):
    def test_case14_unit_file_settings_and_systemd_parse(self) -> None:
        text = UNIT.read_text()
        for line in ("Type=simple", "ExecStart=%h/.local/bin/p90-factory-start", "Restart=on-failure", "RestartSec=60",
                     "Nice=10", "MemoryMax=6G", "Environment=TMPDIR=%h/.cache/p90-tmp", "Environment=PYTHONUNBUFFERED=1",
                     "KillSignal=SIGTERM", "TimeoutStopSec=60", "WantedBy=default.target"):
            self.assertIn(line, text.splitlines())
        if not shutil.which("systemd-analyze"):
            self.skipTest("systemd-analyze is not installed")
        # A stand-in for the operator's wrapper, and system mode: --user needs a login session CI lacks.
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / UNIT.name
            unit.write_text(re.sub(r"(?m)^ExecStart=.*$", "ExecStart=/bin/true", text))
            done = subprocess.run(["systemd-analyze", "verify", str(unit)], capture_output=True, text=True)
        # The host's own units may print warnings of their own; only lines about this unit count.
        ours = [line for line in (done.stdout + done.stderr).splitlines() if UNIT.name in line]
        self.assertEqual((done.returncode, ours), (0, []))
