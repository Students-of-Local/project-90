"""Resumable family work queue.

A row's `stage` is the last stage that finished: its commit is made and pushed before the
row moves. Whatever a stage was doing when it stopped is thrown away and redone with the
same seeds, inside a git worktree that only the queue uses.
"""
from __future__ import annotations

import fcntl
import json
import logging
import os
import re
import sqlite3
import subprocess
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from p90.factory.lanes import LaneConfig, load_lanes
from p90.factory.ledger import Ledger, lane_status, state_dir
from p90.factory.router import RouteError
from p90.schema import repo_root
from p90.webhook import emit_webhook_event

LOG = logging.getLogger("p90.factory")
STAGES = ("claimed", "spec", "generator", "dev_eval", "heldout", "certified", "pr")
DEFAULT_SEEDS = (0, 1, 2)
FAMILY_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
# The live board has its own stage names; writing the spec and the generator is authoring there.
BOARD_STAGES = {
    "claimed": "claimed", "spec": "authoring", "generator": "authoring", "dev_eval": "dev_eval",
    "heldout": "heldout_eval", "certified": "certified", "pr": "pr_open",
}
SCHEMA = """CREATE TABLE IF NOT EXISTS families (
    id TEXT PRIMARY KEY, stage TEXT NOT NULL, lane_last_used TEXT NOT NULL DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0, parked_reason TEXT NOT NULL DEFAULT '',
    branch TEXT NOT NULL, last_commit TEXT NOT NULL, seeds TEXT NOT NULL)"""


class QueueError(RuntimeError):
    """Fixed text only: it is stored as a parked reason."""


class LeakedCredential(QueueError):
    pass


@dataclass(frozen=True)
class StageContext:
    family_id: str
    stage: str
    seeds: tuple[int, ...]
    worktree: Path
    lane_last_used: str


def emit_progress_webhook(event: dict) -> None:
    """Send one stage change with the webhook emitter. Nothing is sent until a webhook is configured."""
    lanes = "; ".join(
        f"{lane['lane']} spent {lane['spent']} left {lane['remaining'] or 'no cap'}" for lane in event["lanes"]
    )
    reason = f" ({event['reason']})" if event["reason"] else ""
    result = emit_webhook_event({
        "stage": "blocked" if event["status"] == "parked" else BOARD_STAGES[event["stage"]],
        "status": event["status"],
        "group_id": event["family_id"],
        "note": f"{event['stage']} {event['status']}{reason}. {lanes}",
    })
    if not result["sent"] and result["reason"] != "unconfigured":
        LOG.warning("progress event not sent: %s", result["reason"])


class Queue:
    def __init__(
        self,
        repo: Path | None = None,
        directory: Path | None = None,
        *,
        cfg: LaneConfig | None = None,
        env: Mapping[str, str] | None = None,
        progress: Callable[[dict], None] = emit_progress_webhook,
    ):
        self.repo = Path(repo or repo_root())
        self.directory = Path(directory) if directory else state_dir()
        self.cfg = cfg or load_lanes()
        self.key_values = self.cfg.secrets(os.environ if env is None else env)
        self.ledger = Ledger(self.directory, secrets=self.key_values)
        self.progress = progress

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self.directory / "queue.db"
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        db = sqlite3.connect(path, timeout=30)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(SCHEMA)
            with db:
                yield db
        finally:
            db.close()

    def rows(self) -> list[dict]:
        with self._db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM families ORDER BY id")]

    def row(self, family_id: str) -> dict | None:
        return next((row for row in self.rows() if row["id"] == family_id), None)

    def _update(self, family_id: str, **fields) -> None:
        values = [self.ledger.redact(v) if isinstance(v, str) else v for v in fields.values()]
        with self._db() as db:
            columns = ", ".join(f"{name} = ?" for name in fields)
            db.execute(f"UPDATE families SET {columns} WHERE id = ?", (*values, family_id))

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.directory / "queue.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise QueueError("another factory command is running") from None
            yield
        finally:
            os.close(fd)

    def _git(self, *args: str, cwd: Path | None = None) -> str:
        done = subprocess.run(["git", *args], cwd=cwd or self.repo, capture_output=True)
        if done.returncode:
            # git's own message can carry a remote URL with a token, so it is not repeated.
            raise QueueError(f"git {args[0]} failed (exit {done.returncode})")
        return done.stdout.decode("utf-8", "replace").strip()

    def _worktree(self, family_id: str, branch: str, start: str) -> Path:
        path = (self.directory / "worktrees" / family_id).resolve()
        if (path / ".git").exists():
            try:
                if (self._git("rev-parse", "--show-toplevel", cwd=path) == str(path)
                        and self._git("rev-parse", "--abbrev-ref", "HEAD", cwd=path) == branch):
                    # Left by a killed git. Nothing else uses this tree while we hold the lock.
                    (path / self._git("rev-parse", "--git-path", "index.lock", cwd=path)).unlink(missing_ok=True)
                    return path
            except QueueError:
                pass
        if path.exists():
            path.rename(path.with_name(f"{family_id}.broken-{time.time_ns()}"))
        # A kill during `worktree add` leaves the entry locked, which prune would skip.
        subprocess.run(["git", "worktree", "unlock", str(path)], cwd=self.repo, capture_output=True)
        self._git("worktree", "prune")
        if self._git("branch", "--list", branch):
            self._git("worktree", "add", "-q", str(path), branch)
        else:
            self._git("worktree", "add", "-q", "-b", branch, str(path), start)
        return path

    def _stage_of_head(self, worktree: Path) -> str:
        return self._git("log", "-1", "--format=%(trailers:key=P90-Stage,valueonly)", cwd=worktree)

    def _commit(self, worktree: Path, family_id: str, stage: str, parent: str) -> None:
        """Exactly one commit per stage, refused if it would carry a key value."""
        self._git("reset", "-q", "--soft", parent, cwd=worktree)
        self._git("add", "-A", cwd=worktree)
        diff = subprocess.run(
            ["git", "diff", "--cached", "--text", "--no-ext-diff", "--no-textconv", parent], cwd=worktree, capture_output=True, check=True
        ).stdout
        if any(value.encode() in diff for value in self.key_values):
            self._git("reset", "-q", "--hard", parent, cwd=worktree)
            self._git("clean", "-qfd", cwd=worktree)
            raise LeakedCredential("stage output contained a credential value; it was discarded")
        message = f"factory({family_id}): {stage}\n\nP90-Stage: {stage}"
        self._git("commit", "-q", "--allow-empty", "-m", message, cwd=worktree)

    def add(self, family_id: str, *, seeds: tuple[int, ...] = DEFAULT_SEEDS, base: str = "origin/main") -> None:
        """Claim a family: its branch gets a claim commit and is pushed. Safe to repeat."""
        if not FAMILY_ID.fullmatch(family_id) or any(value in family_id for value in self.key_values):
            raise QueueError("family id must be lowercase letters, digits and hyphens")
        with self._exclusive():
            if self.row(family_id):
                raise QueueError(f"family {family_id} is already queued")
            branch = f"factory/family-{family_id}"
            self._git("fetch", "-q", "origin")
            worktree = self._worktree(family_id, branch, base)
            if self._stage_of_head(worktree) != STAGES[0]:
                self._commit(worktree, family_id, STAGES[0], self._git("rev-parse", "HEAD", cwd=worktree))
            self._git("push", "-q", "-u", "origin", branch, cwd=worktree)
            with self._db() as db:
                db.execute(
                    "INSERT INTO families (id, stage, branch, last_commit, seeds) VALUES (?, ?, ?, ?, ?)",
                    (family_id, STAGES[0], branch, self._git("rev-parse", "HEAD", cwd=worktree), json.dumps(list(seeds))),
                )
            self._emit(family_id, STAGES[0], "advanced")

    def resume(self, runner: Callable[[StageContext], None], family_id: str | None = None) -> list[dict]:
        """Carry every unfinished family forward until it finishes or has to park."""
        with self._exclusive():
            if family_id is not None and not self.row(family_id):
                raise QueueError(f"family {family_id} is not queued")
            for row in self.rows():
                if row["stage"] == STAGES[-1] or family_id not in (None, row["id"]):
                    continue
                try:
                    self._advance_family(row["id"], runner)
                except (RouteError, QueueError) as error:
                    self._park(row["id"], str(error))
                except Exception as exc:  # the message is not trusted to be free of secrets
                    self._park(row["id"], type(exc).__name__)
        return self.rows()

    def _advance_family(self, family_id: str, runner: Callable[[StageContext], None]) -> None:
        row = self.row(family_id)
        while row["stage"] != STAGES[-1]:
            stage = STAGES[STAGES.index(row["stage"]) + 1]
            parent = row["last_commit"]
            worktree = self._worktree(family_id, row["branch"], parent)
            committed = (
                self._git("rev-parse", "HEAD", cwd=worktree) != parent
                and self._stage_of_head(worktree) == stage
                and self._git("rev-parse", "HEAD^", cwd=worktree) == parent
            )
            if not committed:  # else: the stage finished and only the push or the row is missing
                self._git("reset", "-q", "--hard", parent, cwd=worktree)
                self._git("clean", "-qfd", cwd=worktree)  # ignored files such as runs/ stay
                self._update(family_id, attempts=row["attempts"] + 1, parked_reason="")
                runner(StageContext(
                    family_id, stage, tuple(json.loads(row["seeds"])), worktree, row["lane_last_used"]
                ))
                self._commit(worktree, family_id, stage, parent)
            self._git("push", "-q", "origin", row["branch"], cwd=worktree)
            self._update(
                family_id, stage=stage, last_commit=self._git("rev-parse", "HEAD", cwd=worktree),
                lane_last_used=self._last_lane(family_id) or row["lane_last_used"], attempts=0, parked_reason="",
            )
            self._emit(family_id, stage, "advanced")
            row = self.row(family_id)

    def _last_lane(self, family_id: str) -> str:
        used = [r["lane"] for r in self.ledger.records() if r.get("family_id") == family_id]
        return used[-1] if used else ""

    def _park(self, family_id: str, reason: str) -> None:
        self._update(family_id, parked_reason=reason, lane_last_used=self._last_lane(family_id))
        self._emit(family_id, self.row(family_id)["stage"], "parked", reason)

    def _emit(self, family_id: str, stage: str, status: str, reason: str = "") -> None:
        try:
            lanes = [
                {
                    "lane": r["lane"], "state": r["state"], "spent": str(r["spent"]),
                    "remaining": None if r["remaining"] is None else str(r["remaining"]),
                }
                for r in lane_status(self.cfg, self.ledger, datetime.now(timezone.utc))
            ]
            self.progress({
                "event": "factory.stage", "family_id": family_id, "stage": stage, "status": status,
                "reason": self.ledger.redact(reason), "lanes": lanes,
            })
        except Exception as exc:  # progress reporting never stops the work
            LOG.warning("progress hook failed: %s", type(exc).__name__)
