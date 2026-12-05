"""`p90 factory daemon`: the queue as a service, with a pause switch, a disk floor and a memory guard."""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import signal
import threading
import urllib.request
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from p90.factory.queue import Stopping
from p90.webhook import _OPENER, validate_webhook_url

LOG = logging.getLogger("p90.factory")
IDLE_SECONDS = 300.0  # between passes, so families added with `p90 factory add` are picked up
PAUSE_POLL_SECONDS = 30.0
MEMORY_WAIT_SECONDS = 60.0
ALERT_TIMEOUT_SECONDS = 10.0
ALERT_ENV, DISK_ENV, MEMORY_ENV = "P90_ALERT_WEBHOOK_URL", "P90_FACTORY_MIN_FREE_GB", "P90_FACTORY_MIN_MEM_GB"
GB = 1024 ** 3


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


def _paused_state(directory: Path) -> dict | None:
    try:
        state = json.loads((directory / "factory" / "PAUSED").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):  # a hand-made, torn or unreadable file still pauses
        state = {}
    return state if isinstance(state, dict) else {}


def paused_line(directory: Path) -> str | None:
    state = _paused_state(directory)
    if state is None:
        return None
    return f"paused: {state.get('reason', '?')} since {state.get('since', '?')}"


def paused_reason(directory: Path) -> str:
    """The PAUSED file's reason as stored, or "" when there is none."""
    reason = (_paused_state(directory) or {}).get("reason")
    return reason if isinstance(reason, str) else ""


def start_paused(directory: Path, redact: Callable[[str], str]) -> None:
    """The first boot pauses; later restarts keep whatever the operator chose."""
    started = directory / "factory" / "STARTED"
    if paused_line(directory) is None and not started.exists():
        pause(directory, "installed", redact)
    started.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    started.write_text(_utc() + "\n", encoding="utf-8")


def read_floors(env: Mapping[str, str]) -> tuple[float, float]:
    """The disk and memory floors in GB; a value that is not a finite number of zero or more raises ValueError."""
    floors = []
    for name, default in ((DISK_ENV, 20.0), (MEMORY_ENV, 3.0)):
        raw = (env.get(name) or "").strip()
        try:
            value = float(raw) if raw else default
        except ValueError:
            value = math.nan
        if not (math.isfinite(value) and value >= 0):
            raise ValueError(f"{name} must be a finite number of GB, zero or more")
        floors.append(value)
    return floors[0], floors[1]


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
        self.disk_floor, self.memory_floor = read_floors(self.env)
        self.announced = False
        self.memory_closed = False  # the gate closed for memory during the pass
        self._last_alert = ""
        self._in_pass = False

    def step(self) -> float:
        """Run at most one pass; return the seconds to wait before the next."""
        if paused_line(self.directory) is not None:
            if not self.announced:
                self.queue._emit_queue("paused", None, paused_reason(self.directory))
                self.announced = True
            return PAUSE_POLL_SECONDS
        self.announced = False
        if self._disk_pause():
            return PAUSE_POLL_SECONDS
        self.memory_closed = False
        if self._memory_low():
            return MEMORY_WAIT_SECONDS
        try:
            self._in_pass = True  # first, so a signal from here on abandons the pass
            if self.stopped.is_set():
                return 0.0
            self.queue.run(self.runner, sleep=self._sleep, gate=self._gate)
        finally:
            self._in_pass = False
        if self.memory_closed:
            return MEMORY_WAIT_SECONDS
        return 0.0 if paused_line(self.directory) is not None else IDLE_SECONDS  # announce a pause at once

    def _gate(self) -> bool:
        """Checked before every family and stage: False once stopping, paused, or under the disk or memory floor."""
        return not (
            self.stopped.is_set() or paused_line(self.directory) is not None or self._disk_pause() or self._memory_low()
        )

    def _memory_low(self) -> bool:
        """Under the memory floor: the pass waits; no PAUSED file and no alert."""
        available = _memory_available_gb(self.meminfo)
        if available is None or available >= self.memory_floor:
            return False
        if not self.memory_closed:
            LOG.warning("pass skipped: %.1f GB memory available, floor %g GB", available, self.memory_floor)
        self.memory_closed = True
        return True

    def _disk_pause(self) -> bool:
        """Under the disk floor: send the one alert, write PAUSED and post the paused event."""
        low = self._low_disk()
        if not low:
            return False
        LOG.warning("factory paused: %s", low)
        self._alert(low)  # first: a disk too full for PAUSED must still raise the alarm
        try:
            pause(self.directory, low, self.queue.ledger.redact)
        except OSError as exc:  # the gate stays closed, and the next poll checks the disk again
            LOG.warning("PAUSED not written: %s", type(exc).__name__)
        self.queue._emit_queue("paused", None, low)
        self.announced = True
        return True

    def _sleep(self, seconds: float) -> None:
        if self.wait(seconds):
            raise Stopping

    def _low_disk(self) -> str | None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        free = min(self.disk_usage(path).free for path in (self.directory, self.queue.repo)) / GB
        return f"disk: {free:.1f} GB free, floor {self.disk_floor:g} GB" if free < self.disk_floor else None

    def _alert(self, reason: str) -> None:
        url = (self.env.get(ALERT_ENV) or "").strip()
        if not url:
            LOG.warning("alert not sent: %s is unset", ALERT_ENV)
            return
        key = f"p90-disk-{datetime.now(timezone.utc):%Y-%m-%d-%H}"
        if key == self._last_alert:  # once an hour at most, when PAUSED could not be written
            return
        self._last_alert = key
        try:
            self.post(url, {"title": "P90 factory paused", "body": reason}, {"Idempotency-Key": key}, ALERT_TIMEOUT_SECONDS)
        except Exception as exc:  # the message may carry the URL, which may carry a token
            LOG.warning("alert not sent: %s", type(exc).__name__)

    def _on_signal(self, signum, frame) -> None:
        first = not self.stopped.is_set()
        self.stopped.set()
        protected = getattr(self.queue, "protected", None)
        if protected:  # a held-out stage cut short spends its blind attempt: it finishes, then the gate ends the pass
            LOG.warning("stop deferred until the %s stage of %s finishes", *protected)
            return
        if self._in_pass and first:  # a second signal must not cut the queue's stop handler short
            raise Stopping  # abandon the stage; it runs again, and an author stage gives its try back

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
