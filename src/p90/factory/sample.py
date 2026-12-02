"""The sample dial and the stage strip: the live page's `sample` and `pipeline` objects, posted while the work runs.

A sample task is certified when a skill certified on origin/main lists its O*NET task id, in progress when a family
covering it is queued, running or done, and failed when a family covering it failed on a student verdict (a held-out,
coverage or certify failure); the highest of those wins. Every other task is untested, including a family parked at
a spec, generator or dev gate, or for an attempt limit, an unchanged rerun or reused cases, which can follow an
attempt that errored before any verdict; untested tasks count as not done.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from p90.catalog import SITE_URL
from p90.factory.credits import ADMIN_ENV, DEADLINE_SECONDS, stop_all
from p90.factory.grade import VERDICT_PREFIXES
from p90.factory.queue import COMMIT_SHA
from p90.webhook import _SEND_ERRORS, _checked_bearer, _format_http_error, _post_json, validate_webhook_url

LOG = logging.getLogger("p90.factory")
SAMPLE_URL_ENV = "P90_SAMPLE_URL"
PIPELINE_URL_ENV = "P90_PIPELINE_URL"
SITE = SITE_URL.rstrip("/")
DEFAULT_SAMPLE_URL = SITE + "/api/sample"
DEFAULT_PIPELINE_URL = SITE + "/api/pipeline"
INTERVAL_SECONDS = 300.0
SAMPLE_PATH = Path("research/frame/sample.jsonl")
META_PATH = Path("research/frame/sample.meta.json")
RANK = {"failed": 1, "in_progress": 2, "certified": 3}
SAMPLE_FAMILY = re.compile(r"s(\d{4})")
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _family_state(row: Mapping) -> str | None:
    if row["status"] in ("queued", "running", "done"):
        return "in_progress"
    if row["status"] == "failed" and str(row.get("parked_reason") or "").startswith(VERDICT_PREFIXES):
        return "failed"
    return None


def sample_states(rows: Iterable[Mapping], sample: list[Mapping], certified_ids: set[str],
                  family_task_ids: Callable[[Mapping], list[str]]) -> dict[int, str]:
    """1-based sample position to `certified`, `in_progress` or `failed`; untested positions are absent."""
    positions: dict[str, list[int]] = {}
    for position, item in enumerate(sample, 1):
        positions.setdefault(str(item["task_id"]), []).append(position)
    states: dict[int, str] = {}

    def mark(position: int, state: str) -> None:
        if RANK[state] > RANK.get(states.get(position, ""), 0):
            states[position] = state

    for task_id, at in positions.items():
        if task_id in certified_ids:
            for position in at:
                mark(position, "certified")
    for row in rows:
        if state := _family_state(row):
            for task_id in family_task_ids(row):
                for position in positions.get(str(task_id), ()):  # a task outside the sample is skipped
                    mark(position, state)
    return states


def _count(states: Mapping[int, str], state: str) -> int:
    return sum(1 for value in states.values() if value == state)


def sample_body(states: Mapping[int, str], sample: list, frame_sha: str) -> dict:
    return {"n": len(sample), "certified": _count(states, "certified"), "failed": _count(states, "failed"),
            "in_progress": _count(states, "in_progress"), "frame_sha": frame_sha}


def pipeline_body(states: Mapping[int, str], n: int, now: datetime) -> dict:
    """`done` counts the tasks a graded skill exists for."""
    done = _count(states, "certified") + _count(states, "failed")
    return {"stage": "authoring", "done": done if n else None, "total": n or None,
            "updated_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


class TaskIds:
    """`family_task_ids`: the family's manifest `onet_task_ids` at its last commit, read once per commit.

    When that manifest is missing or unreadable, a family `sNNNN` covers sample position NNNN and any other covers
    nothing. Only `skills/<id>/manifest.json` is ever read.
    """

    def __init__(self, sample: list[Mapping], run_git: Callable[..., subprocess.CompletedProcess]) -> None:
        self.sample = sample
        self.run_git = run_git
        self._read: dict[tuple[str, str], list[str] | None] = {}

    def _manifest(self, family_id: str, commit: str) -> list[str] | None:
        if not (SAFE_ID.fullmatch(family_id) and COMMIT_SHA.fullmatch(commit)):
            return None
        if (family_id, commit) not in self._read:
            done = self.run_git("show", f"{commit}:skills/{family_id}/manifest.json")
            ids = None
            if not done.returncode:
                try:
                    found = json.loads(done.stdout).get("onet_task_ids")
                    ids = [str(task_id) for task_id in found] if isinstance(found, list) else None
                except (ValueError, AttributeError):
                    ids = None
            self._read[(family_id, commit)] = ids
        return self._read[(family_id, commit)]

    def __call__(self, row: Mapping) -> list[str]:
        ids = self._manifest(str(row["id"]), str(row.get("last_commit") or ""))
        if ids is not None:
            return ids
        match = SAMPLE_FAMILY.fullmatch(str(row["id"]))
        position = int(match.group(1)) if match else 0
        return [str(self.sample[position - 1]["task_id"])] if 1 <= position <= len(self.sample) else []


def load_sample(root: Path) -> tuple[list[dict], str]:
    """The sample rows in file order and the frame's sha."""
    lines = (root / SAMPLE_PATH).read_text(encoding="utf-8").splitlines()
    meta = json.loads((root / META_PATH).read_text(encoding="utf-8"))
    return [json.loads(line) for line in lines if line.strip()], str(meta["frame_sha256"])


def _shown(run_git: Callable[..., subprocess.CompletedProcess], commit: str, path: str):
    done = run_git("show", f"{commit}:{path}")
    try:
        return None if done.returncode else json.loads(done.stdout)
    except ValueError:
        return None


def certified_ids(run_git: Callable[..., subprocess.CompletedProcess], commit: str) -> set[str]:
    """The O*NET task ids listed by every skill whose `results/<id>/p90-cert.json` at `commit` says certified.

    The cert is the catalog's own report, read the way `collect_latest_results` reads it. Only cert and manifest
    files are read, never a held-out result.
    """
    listed = run_git("ls-tree", "--name-only", commit, "results/")
    ids: set[str] = set()
    for folder in ([] if listed.returncode else listed.stdout.decode().splitlines()):
        cert = _shown(run_git, commit, f"{folder}/p90-cert.json")
        if not isinstance(cert, dict) or cert.get("certified") is not True:
            continue
        skill = str(cert.get("skill_id") or folder.rsplit("/", 1)[-1])
        manifest = _shown(run_git, commit, f"skills/{skill}/manifest.json") if SAFE_ID.fullmatch(skill) else None
        found = manifest.get("onet_task_ids") if isinstance(manifest, dict) else None
        if isinstance(found, list):
            ids.update(str(task_id) for task_id in found)
    return ids


class SampleEmitter:
    """Posts the sample body, then the pipeline body, at start and every `interval` seconds until stopped."""

    def __init__(self, queue, *, interval: float = INTERVAL_SECONDS) -> None:
        self.queue = queue
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._task_ids: TaskIds | None = None
        self._certified: tuple[str, set[str]] = ("", set())  # (origin/main sha, its certified ids)
        self._fetched_at: float | None = None

    @staticmethod
    def urls() -> tuple[str, str]:
        return (validate_webhook_url(os.environ.get(SAMPLE_URL_ENV) or DEFAULT_SAMPLE_URL),
                validate_webhook_url(os.environ.get(PIPELINE_URL_ENV) or DEFAULT_PIPELINE_URL))

    def start(self) -> bool:
        """False, and nothing is posted, when no admin bearer is set."""
        bearer = (os.environ.get(ADMIN_ENV) or "").strip()
        if not bearer:
            LOG.info("sample not posted: %s is unset", ADMIN_ENV)
            return False
        try:
            urls, bearer = self.urls(), _checked_bearer(bearer, ADMIN_ENV)
        except ValueError as exc:
            LOG.warning("sample not posted: %s", exc)
            return False
        self._thread = threading.Thread(target=self._work, args=(urls, bearer), name="p90-sample", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        stop_all(self)

    def _work(self, urls: tuple[str, str], bearer: str) -> None:
        while True:
            self.post(urls, bearer)
            if self._stop.wait(self.interval):
                return

    def bodies(self) -> tuple[dict, dict]:
        root = Path(self.queue.repo)
        sample, frame_sha = load_sample(root)
        if self._task_ids is None or self._task_ids.sample != sample:
            self._task_ids = TaskIds(sample, self.queue._run_git)  # the queue's git, with every key stripped
        states = sample_states(self.queue.rows(), sample, self.certified(), self._task_ids)
        return sample_body(states, sample, frame_sha), pipeline_body(states, len(sample), self.queue.now())

    def fetch(self) -> None:
        """Fetches origin main at most once per interval; a failure keeps the last fetched origin/main."""
        if self._fetched_at is not None and time.monotonic() - self._fetched_at < self.interval:
            return
        self._fetched_at = time.monotonic()
        try:
            with self.queue._repo_lock():  # the lock the queue holds around its own fetch and worktree changes
                done = self.queue._run_git("fetch", "-q", "origin", "main")
            if done.returncode:
                LOG.warning("sample: origin main not fetched: git exit %s", done.returncode)
        except Exception as exc:  # its message may carry a value
            LOG.warning("sample: origin main not fetched: %s", type(exc).__name__)

    def certified(self) -> set[str]:
        """The certified ids on origin/main, fetched first; read again only when it moves."""
        self.fetch()
        done = self.queue._run_git("rev-parse", "--verify", "-q", "origin/main^{commit}")
        commit = "" if done.returncode else done.stdout.decode().strip()
        if not commit:
            raise LookupError("origin/main is missing")
        if commit != self._certified[0]:
            self._certified = (commit, certified_ids(self.queue._run_git, commit))
        return self._certified[1]

    def post(self, urls: tuple[str, str], bearer: str) -> None:
        try:
            bodies = self.bodies()
        except Exception as exc:  # the poster never stops the work, and its message may carry a value
            LOG.warning("sample not posted: %s", type(exc).__name__)
            return
        for name, url, body in zip(("sample", "pipeline"), urls, bodies):
            try:
                _post_json(url, bearer, body, DEADLINE_SECONDS, DEADLINE_SECONDS)
            except _SEND_ERRORS as exc:
                LOG.warning("%s not posted: %s", name, _format_http_error(exc))
            except Exception as exc:  # one failed post never stops the other
                LOG.warning("%s not posted: %s", name, type(exc).__name__)
