"""The factory daemon: pause switch, start paused, disk floor, memory guard, SIGTERM, unit file (A4)."""
from __future__ import annotations

import contextlib
import errno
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
from p90.factory import credits as credits_module
from p90.factory.credits import CreditsEmitter
from p90.factory.land import PrLander
from p90.factory.sample import SampleEmitter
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

    def _emit_queue(self, status: str, until, reason: str = "") -> None:
        self.events.append(status)

    def run(self, runner, *, sleep, gate=None) -> list:
        self.runs += 1
        return []


class RecordingEvent(threading.Event):
    """Notes whether a pass was marked as started each time the stop flag is read."""

    def __init__(self) -> None:
        super().__init__()
        self.daemon: d.Daemon | None = None
        self.seen: list[bool] = []

    def is_set(self) -> bool:
        self.seen.append(self.daemon._in_pass)
        return super().is_set()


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


    def test_m2_pause_unpause_pause_posts_paused_twice(self) -> None:
        daemon = self.daemon()
        d.pause(self.queue.directory, "one", str)
        daemon.step()
        d.unpause(self.queue.directory)
        daemon.step()
        d.pause(self.queue.directory, "two", str)
        daemon.step()
        self.assertEqual((self.queue.events, self.queue.runs), (["paused", "paused"], 1))

    def test_m2_low_disk_on_the_repo_filesystem_alone_pauses(self) -> None:
        disk = lambda path: SimpleNamespace(free=(1 if Path(path) == self.queue.repo else 100) * d.GB)  # noqa: E731
        daemon = d.Daemon(self.queue, None, env={d.ALERT_ENV: ""}, disk_usage=disk, meminfo=self.root / "none")
        with self.assertLogs("p90.factory"):
            self.assertEqual(daemon.step(), 30)
        self.assertIn("disk: 1.0 GB free, floor 20 GB", self.paused())
        self.assertEqual(self.queue.runs, 0)

    def test_m2_stopping_is_a_base_exception_and_not_an_exception(self) -> None:
        self.assertTrue(issubclass(d.Stopping, BaseException) and not issubclass(d.Stopping, Exception))

    def test_only_the_first_signal_in_a_pass_raises(self) -> None:
        daemon = self.daemon()
        daemon._in_pass = True
        with self.assertRaises(d.Stopping):
            daemon._on_signal(signal.SIGTERM, None)
        daemon._on_signal(signal.SIGTERM, None)  # lands in the queue's stop handler: it must finish its write
        self.assertTrue(daemon.stopped.is_set())

    def test_l3_a_paused_file_that_is_not_a_json_object_or_unreadable_still_pauses(self) -> None:
        paused = self.queue.directory / "factory" / "PAUSED"
        paused.parent.mkdir(parents=True)
        for body in ("1", "[]", '"x"', "null", "{torn"):
            paused.write_text(body)
            self.assertEqual(self.paused(), "paused: ? since ?")
        paused.unlink()
        paused.mkdir()
        self.assertEqual(self.paused(), "paused: ? since ?")
        self.assertEqual(self.daemon().step(), 30)

    def test_l5_a_pass_is_marked_started_before_the_stop_flag_is_read(self) -> None:
        daemon = self.daemon()
        daemon.stopped = RecordingEvent()
        daemon.stopped.daemon = daemon
        daemon.step()
        self.assertEqual((daemon.stopped.seen, self.queue.runs), ([True], 1))


class DaemonQueueCase(QueueHarness):
    def gated(self, runner, **env) -> d.Daemon:
        env = {d.DISK_ENV: "0", d.MEMORY_ENV: "0", **env}
        return d.Daemon(self.queue, runner, env=env, meminfo=self.root / "none", wait=lambda seconds: True)

    def test_h1_a_pause_written_during_the_first_stage_starts_no_further_work(self) -> None:
        for family in ("f1", "f2", "f3"):
            self.queue.add(family)
        calls: list[str] = []
        self.queue.grader = lambda ctx: (calls.append("grade"), grade(ctx))

        def runner(ctx) -> None:
            calls.append(ctx.stage)
            if len(calls) == 1:
                d.pause(self.state, "operator pause", str)
            write_cases(ctx)

        events, waits = [], []
        self.queue.progress = events.append
        daemon = self.gated(runner)
        daemon.wait = lambda seconds: waits.append(seconds) or len(waits) > 1
        daemon.serve()
        self.assertEqual(calls, ["spec"])
        self.assertTrue(all(row["status"] == "queued" for row in self.queue.rows()))
        self.assertEqual([e["status"] for e in events if e["event"] == "factory.queue"], ["paused"])  # no `parked`
        self.assertEqual(waits, [0.0, 30])  # a pass that ends paused announces at once

    def test_r2_memory_under_the_floor_during_a_stage_closes_the_gate_without_pausing(self) -> None:
        for family in ("f1", "f2"):
            self.queue.add(family)
        meminfo, calls, waits = self.root / "meminfo", [], []
        meminfo.write_text(f"MemAvailable: {10 * 1024 * 1024} kB\n")

        def runner(ctx) -> None:
            calls.append(ctx.stage)
            meminfo.write_text(f"MemAvailable: {1024 * 1024} kB\n")
            write_cases(ctx)

        daemon = self.gated(runner, **{d.MEMORY_ENV: "3"})
        daemon.meminfo, daemon.wait = meminfo, lambda seconds: waits.append(seconds) or True
        with self.assertLogs("p90.factory"):
            daemon.serve()
        self.assertEqual((calls, d.paused_line(self.state), waits), (["spec"], None, [60]))

    def test_r2_a_full_disk_that_cannot_hold_paused_still_alerts_once_and_stays_closed(self) -> None:
        self.queue.add("f1")
        calls, posts = [], []

        def full(*args, **kwargs):
            raise OSError(errno.ENOSPC, "No space left on device")

        daemon = self.gated(lambda ctx: calls.append(ctx.stage), **{d.DISK_ENV: "20", d.ALERT_ENV: "https://hooks.example.invalid/x"})
        daemon.disk_usage, daemon.post = (lambda path: SimpleNamespace(free=0)), (lambda *call: posts.append(call))
        waits: list[float] = []
        daemon.wait = lambda seconds: waits.append(seconds) or len(waits) > 1  # two steps, then stop
        with mock.patch.object(d, "pause", full), self.assertLogs("p90.factory") as logs:
            daemon.serve()
        self.assertEqual((calls, len(posts), waits), ([], 1, [30, 30]))
        self.assertIn("PAUSED not written: OSError", "\n".join(logs.output))

    def test_h1_disk_under_the_floor_after_the_first_stage_runs_no_further_stage(self) -> None:
        for family in ("f1", "f2"):
            self.queue.add(family)
        free, calls = [100.0], []

        def runner(ctx) -> None:
            calls.append(ctx.stage)
            free[0] = 1.0
            write_cases(ctx)

        daemon = self.gated(runner, **{d.DISK_ENV: "20"})
        daemon.disk_usage = lambda path: SimpleNamespace(free=free[0] * d.GB)
        with self.assertLogs("p90.factory"):
            daemon.serve()
        self.assertEqual(calls, ["spec"])
        self.assertIn("disk: 1.0 GB free, floor 20 GB", d.paused_line(self.state))

    def test_h1_a_stage_that_swallows_stopping_still_ends_the_pass(self) -> None:
        self.queue.add("f1")
        calls: list[str] = []

        def runner(ctx) -> None:
            calls.append(ctx.stage)
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(5)
            except BaseException:  # a stage that hides the stop
                pass
            write_cases(ctx)

        self.gated(runner).serve()
        self.assertEqual((calls, self.family()["stage"]), (["spec"], "spec"))

    def test_h1_a_closed_gate_starts_no_family(self) -> None:
        self.queue.add("f1")
        with mock.patch.object(self.queue, "_resume_family") as resume_family:
            rows = self.queue.run(write_cases, sleep=self.fail, gate=lambda: False)
        self.assertEqual((resume_family.call_count, rows[0]["status"]), (0, "queued"))

    def test_h1_queue_sleep_waits_in_30s_slices_and_rechecks_the_gate(self) -> None:
        slept: list[float] = []
        self.queue._sleep(100, slept.append, lambda: True)
        self.assertEqual(slept, [30, 30, 30, 10])
        slept.clear()
        opens = iter([True, True, False])
        self.queue._sleep(100, slept.append, lambda: next(opens))
        self.assertEqual(slept, [30, 30])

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
                mock.patch.object(credits_module, "stop_all", wraps=credits_module.stop_all) as stop, \
                mock.patch.object(WebhookProgress, "flush", autospec=True, side_effect=WebhookProgress.flush) as flush:
            code, _, _ = self.run_cli("daemon", "--runner", "fake_daemon_runner:run", "--grader", "fake_daemon_runner:grade")
        self.assertEqual((code, stop.call_count, flush.call_count, self.family()["stage"]), (0, 1, 1, "pr"))
        self.assertEqual([type(poster) for poster in stop.call_args.args], [CreditsEmitter, SampleEmitter, PrLander])
        self.assertLess(time.monotonic() - sent[0], 2)
        self.assertEqual(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)

    def test_m2_sigterm_during_a_runner_stage_exits_0_within_2s_and_runs_no_later_stage(self) -> None:
        os.environ.update({d.DISK_ENV: "0", d.MEMORY_ENV: "0"})
        self.run_cli("add", "f1")
        calls, sent = [], []

        def runner(ctx) -> None:
            calls.append(ctx.stage)
            sent.append(time.monotonic())
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(5)
            write_cases(ctx)

        module = types.ModuleType("fake_stage_runner")
        module.run, module.grade = runner, grade
        with mock.patch.dict(sys.modules, {"fake_stage_runner": module}):
            code, _, _ = self.run_cli("daemon", "--runner", "fake_stage_runner:run", "--grader", "fake_stage_runner:grade")
        self.assertLess(time.monotonic() - sent[0], 2)
        row = self.family()  # the stopped stage gave its try back
        self.assertEqual((code, calls, row["status"], row["stage"], row["attempts"]), (0, ["spec"], "queued", "claimed", 0))
        d.Daemon(self.queue, write_cases, meminfo=self.root / "none", wait=lambda seconds: True).serve()
        self.assertEqual(self.family()["stage"], "pr")  # the abandoned stage is redone on the next start

    def test_l4_a_bad_floor_exits_2_naming_the_variable(self) -> None:
        self.assertEqual(d.read_floors({}), (20, 3))
        self.assertEqual(d.read_floors({d.DISK_ENV: "12.5", d.MEMORY_ENV: "0"}), (12.5, 0))
        for name in (d.DISK_ENV, d.MEMORY_ENV):
            for value in ("20GB", "nan", "inf", "-1"):
                with self.assertRaisesRegex(ValueError, name):
                    d.read_floors({name: value})
                with mock.patch.dict(os.environ, {name: value}):
                    code, _, err = self.run_cli("daemon", "--runner", "json:dumps")
                self.assertEqual((code, name in err), (2, True), (name, value))

    def test_case11_pause_then_status_prints_the_reason_first(self) -> None:
        self.assertEqual(self.run_cli("pause", "--reason", "x")[:2], (0, "paused\n"))
        code, out, _ = self.run_cli("status")
        self.assertRegex(out.splitlines()[0], r"^paused: x since \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.run_cli("unpause")[:2], (0, "unpaused\n"))
        self.assertNotIn("paused", self.run_cli("status")[1])

    def test_case12_unpause_when_not_paused(self) -> None:
        self.assertEqual(self.run_cli("unpause")[:2], (0, "not paused\n"))

    def test_case13_a_key_in_the_reason_is_stored_and_printed_redacted(self) -> None:
        os.environ["P90_CLAUDE_2_KEY"] = PLANTED
        self.run_cli("pause", "--reason", f"rotating {PLANTED}")
        stored = (Path(os.environ[STATE_ENV]) / "factory" / "PAUSED").read_text()
        _, out, _ = self.run_cli("status")
        self.assertEqual((PLANTED in stored + out, out.splitlines()[0].startswith("paused: rotating [REDACTED] since")), (False, True))


class UnitFileCase(unittest.TestCase):
    def test_case14_unit_file_settings_and_systemd_parse(self) -> None:
        text = UNIT.read_text()
        for line in ("Type=simple", "ExecStart=%h/.local/bin/p90-factory-start", "Restart=on-failure", "RestartSec=60",
                     "Nice=10", "MemoryMax=6G", "Environment=TMPDIR=%h/.cache/p90-tmp", "Environment=PYTHONUNBUFFERED=1",
                     "KillSignal=SIGTERM", "KillMode=mixed", "TimeoutStopSec=3600", "WantedBy=default.target"):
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
