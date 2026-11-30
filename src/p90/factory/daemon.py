"""`p90 factory daemon`: the queue as a service, with a pause switch, a disk floor and a memory guard."""
from __future__ import annotations

import json
import logging
import os
import shutil
import signal
import threading
import urllib.request
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from p90.webhook import _OPENER, validate_webhook_url

LOG = logging.getLogger("p90.factory")
IDLE_SECONDS = 300.0  # between passes, so families added with `p90 factory add` are picked up
PAUSE_POLL_SECONDS = 30.0
MEMORY_WAIT_SECONDS = 60.0
ALERT_TIMEOUT_SECONDS = 10.0
ALERT_ENV, DISK_ENV, MEMORY_ENV = "P90_ALERT_WEBHOOK_URL", "P90_FACTORY_MIN_FREE_GB", "P90_FACTORY_MIN_MEM_GB"
GB = 1024 ** 3


class Stopping(BaseException):
    """Raised on SIGTERM or SIGINT mid-pass; a BaseException so no `except Exception` parks a family for it."""


def _utc(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def pause(directory: Path, reason: str, redact: Callable[[str], str], now: datetime | None = None) -> None:
    (directory / "factory").mkdir(mode=0o700, parents=True, exist_ok=True)
    body = json.dumps({"reason": redact(reason), "since": _utc(now)})
    (directory / "factory" / "PAUSED").write_text(body + "\n", encoding="utf-8")


def unpause(directory: Path) -> bool:
    try:
        (directory / "factory" / "PAUSED").unlink()
    except FileNotFoundError:
        return False
    return True


def paused_line(directory: Path) -> str | None:
    try:
        state = json.loads((directory / "factory" / "PAUSED").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError:  # a hand-made or torn file still pauses
        state = {}
    return f"paused: {state.get('reason', '?')} since {state.get('since', '?')}"


def start_paused(directory: Path, redact: Callable[[str], str]) -> None:
    """The first boot pauses; later restarts keep whatever the operator chose."""
    started = directory / "factory" / "STARTED"
    if paused_line(directory) is None and not started.exists():
        pause(directory, "installed", redact)
    started.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    started.write_text(_utc() + "\n", encoding="utf-8")


def post_alert(url: str, body: dict, headers: dict, timeout: float) -> None:
    request = urllib.request.Request(
        validate_webhook_url(url), data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", **headers},
    )
    with _OPENER.open(request, timeout=timeout) as response:
        response.read()


def _memory_available_gb(path: Path) -> float | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024 / GB
    return None


class Daemon:
    """One pass per loop: pause switch, disk floor, memory guard, then `queue.run`, then the idle wait."""

    def __init__(
        self, queue, runner, *, env: Mapping[str, str] | None = None, wait: Callable[[float], bool] | None = None,
        disk_usage=shutil.disk_usage, meminfo: Path = Path("/proc/meminfo"), post=post_alert,
    ) -> None:
        self.queue, self.runner, self.env = queue, runner, os.environ if env is None else env
        self.stopped = threading.Event()
        self.wait = wait or self.stopped.wait  # True once the daemon is stopping
        self.disk_usage, self.meminfo, self.post = disk_usage, meminfo, post
        self.directory = Path(queue.directory)
        self.announced = False
        self._in_pass = False

    def step(self) -> float:
        """Run at most one pass; return the seconds to wait before the next."""
        if paused_line(self.directory) is not None:
            if not self.announced:
                self.queue._emit_queue("paused", None)
                self.announced = True
            return PAUSE_POLL_SECONDS
        self.announced = False
        low = self._low_disk()
        if low:
            pause(self.directory, low, self.queue.ledger.redact)
            LOG.warning("factory paused: %s", low)
            self.queue._emit_queue("paused", None)
            self.announced = True
            self._alert(low)
            return PAUSE_POLL_SECONDS
        floor = float(self.env.get(MEMORY_ENV) or 3)
        available = _memory_available_gb(self.meminfo)
        if available is not None and available < floor:
            LOG.warning("pass skipped: %.1f GB memory available, floor %g GB", available, floor)
            return MEMORY_WAIT_SECONDS
        if self.stopped.is_set():
            return 0.0
        self._in_pass = True
        try:
            self.queue.run(self.runner, sleep=self._sleep)
        finally:
            self._in_pass = False
        return IDLE_SECONDS

    def _sleep(self, seconds: float) -> None:
        if self.wait(seconds):
            raise Stopping

    def _low_disk(self) -> str | None:
        floor = float(self.env.get(DISK_ENV) or 20)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        free = min(self.disk_usage(path).free for path in (self.directory, self.queue.repo)) / GB
        return f"disk: {free:.1f} GB free, floor {floor:g} GB" if free < floor else None

    def _alert(self, reason: str) -> None:
        url = (self.env.get(ALERT_ENV) or "").strip()
        if not url:
            LOG.warning("alert not sent: %s is unset", ALERT_ENV)
            return
        key = f"p90-disk-{datetime.now(timezone.utc):%Y-%m-%d-%H}"
        try:
            self.post(url, {"title": "P90 factory paused", "body": reason}, {"Idempotency-Key": key}, ALERT_TIMEOUT_SECONDS)
        except Exception as exc:  # the message may carry the URL, which may carry a token
            LOG.warning("alert not sent: %s", type(exc).__name__)

    def _on_signal(self, signum, frame) -> None:
        self.stopped.set()
        if self._in_pass:
            raise Stopping  # abandon the stage the way a kill does; the queue is crash safe

    def serve(self) -> None:
        """Loop until SIGTERM or SIGINT."""
        previous = {sig: signal.signal(sig, self._on_signal) for sig in (signal.SIGTERM, signal.SIGINT)}
        try:
            while not self.stopped.is_set():
                if self.wait(self.step()):
                    break
        except Stopping:
            pass
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
        LOG.info("factory daemon stopped")
