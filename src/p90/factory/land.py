"""Auto-sync and land certified `factory/family-*` pull requests FIFO under a host lock."""
from __future__ import annotations

import fcntl
import json
import logging
import re
import shutil
import subprocess
import threading
from collections.abc import Callable, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from p90.catalog import build_site
from p90.factory.daemon import paused_line
from p90.factory.grade import git_env
from p90.factory.lanes import GIT_SAFE
from p90.factory.ledger import state_dir
from p90.schema import repo_root, validate_repo
from p90.scoreboard import render_scoreboard, sync_readme_counts

LOG = logging.getLogger("p90.factory")
INTERVAL_SECONDS = 60.0
FAMILY_BRANCH_RE = re.compile(r"^factory/family-([a-z0-9][a-z0-9-]{0,63})$")
GENERATED_PATHS = frozenset({
    "README.md", "docs/SCOREBOARD.md", "site/catalog.json", "site/index.html", "site/status.json",
})
PR_FIELDS = "number,headRefName,headRefOid,isDraft,isCrossRepository,mergeable,statusCheckRollup"
PENDING_STATUSES = frozenset({"QUEUED", "IN_PROGRESS", "PENDING", "EXPECTED", "WAITING"})


@dataclass(frozen=True)
class LandResult:
    action: str
    pr: int | None = None
    family_id: str | None = None
    detail: str = ""


def classify_checks(rollup: Iterable[Mapping]) -> str:
    """Return 'passed', 'failed', or 'pending' for a PR's statusCheckRollup."""
    items = [item for item in rollup if isinstance(item, Mapping)]
    if not items:
        return "pending"
    rollup_check = None
    for item in items:
        status = str(item.get("status") or item.get("state") or "").upper()
        if status and status != "COMPLETED":
            return "pending"
        if item.get("name") == "check":
            rollup_check = item
    if rollup_check is None:
        return "pending"
    conclusion = str(rollup_check.get("conclusion") or "").upper()
    if not conclusion or conclusion in PENDING_STATUSES:
        return "pending"
    return "passed" if conclusion == "SUCCESS" else "failed"


def cert_ok(root: Path, family_id: str) -> bool:
    """True only when `results/<family_id>/p90-cert.json` records a 0-failure >=30-trial certification."""
    path = root / "results" / family_id / "p90-cert.json"
    if path.is_symlink() or not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (
        isinstance(data, dict) and data.get("skill_id") == family_id and data.get("certified") is True
        and data.get("security_passed") is True and data.get("distilled_failures") == 0
        and isinstance(data.get("distilled_total"), int) and data["distilled_total"] >= 30
    )


def pick_oldest_family_pr(prs: Iterable[Mapping]) -> tuple[Mapping, str] | None:
    """Pick the oldest non-draft, same-repo `factory/family-*` PR, or None."""
    candidates: list[tuple[int, Mapping, str]] = []
    for pr in prs:
        if not isinstance(pr, Mapping) or pr.get("isDraft") or pr.get("isCrossRepository"):
            continue
        match = FAMILY_BRANCH_RE.match(str(pr.get("headRefName") or ""))
        if match:
            candidates.append((int(pr["number"]), pr, match.group(1)))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    _, chosen, family_id = candidates[0]
    return chosen, family_id


@contextmanager
def _try_lock(path: Path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("a+") as fd:
        try:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(fd.fileno(), fcntl.LOCK_UN)


def _sh(run: Callable, argv: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess:
    full = ["git", *GIT_SAFE, *argv[1:]] if argv[0] == "git" else argv
    done = run(full, cwd=cwd, capture_output=True, env=git_env())
    if check and done.returncode:
        raise RuntimeError(f"{argv[0]} {argv[1]} failed (exit {done.returncode})")
    return done


def _regenerate(worktree: Path) -> None:
    out = worktree / "docs" / "SCOREBOARD.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_scoreboard(worktree), encoding="utf-8")
    sync_readme_counts(worktree)
    build_site(worktree, out_dir=worktree / "site")


def _reset_worktree(run: Callable, repo: Path, worktree: Path, ref: str | None) -> None:
    if worktree.exists():
        _sh(run, ["git", "worktree", "remove", "--force", str(worktree)], repo, check=False)
        if worktree.exists():
            shutil.rmtree(worktree, ignore_errors=True)
    _sh(run, ["git", "worktree", "prune"], repo, check=False)
    if ref is not None:
        worktree.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        _sh(run, ["git", "worktree", "add", "--detach", "--force", str(worktree), ref], repo)


def _land_one(
    repo: Path, state: Path, *, run: Callable = subprocess.run,
    regenerate: Callable[[Path], None] = _regenerate, validate: Callable[[Path], list[str]] = validate_repo,
) -> LandResult:
    listed = _sh(run, ["gh", "pr", "list", "--base", "main", "--state", "open", "--limit", "50", "--json", PR_FIELDS], repo)
    picked = pick_oldest_family_pr(json.loads(listed.stdout.decode("utf-8", "replace") or "[]"))
    if picked is None:
        return LandResult("idle")
    pr, family_id = picked
    number, branch, head_sha = int(pr["number"]), str(pr["headRefName"]), str(pr["headRefOid"])
    check_state = classify_checks(pr.get("statusCheckRollup") or ())
    if check_state == "pending":
        return LandResult("waiting", number, family_id, "CI running")

    _sh(run, ["git", "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main",
              f"+refs/heads/{branch}:refs/remotes/origin/{branch}"], repo)
    worktree = state / "factory" / "land-worktree"
    _reset_worktree(run, repo, worktree, f"origin/{branch}")
    try:
        if _sh(run, ["git", "rev-parse", "HEAD"], worktree).stdout.decode().strip() != head_sha:
            return LandResult("waiting", number, family_id, "head moved during fetch")
        if not cert_ok(worktree, family_id):
            return LandResult("uncertified", number, family_id, "p90-cert.json missing or failed")

        main_ancestor = _sh(run, ["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                            worktree, check=False).returncode == 0
        if check_state == "passed" and str(pr.get("mergeable") or "").upper() == "MERGEABLE" and main_ancestor:
            _sh(run, ["gh", "pr", "merge", str(number), "--merge", "--match-head-commit", head_sha], repo)
            LOG.info("family %s: merged PR #%d (%s)", family_id, number, head_sha[:12])
            return LandResult("merged", number, family_id)

        if not main_ancestor:
            if _sh(run, ["git", "merge", "--no-edit", "origin/main"], worktree, check=False).returncode:
                unmerged = {
                    line.strip() for line in _sh(run, ["git", "diff", "--name-only", "--diff-filter=U"], worktree)
                    .stdout.decode("utf-8", "replace").splitlines() if line.strip()
                }
                if not unmerged or not unmerged.issubset(GENERATED_PATHS):
                    _sh(run, ["git", "merge", "--abort"], worktree, check=False)
                    return LandResult("conflict", number, family_id, ", ".join(sorted(unmerged))[:120])
                _sh(run, ["git", "checkout", "--theirs", "--", *sorted(unmerged)], worktree)
                _sh(run, ["git", "add", "--", *sorted(unmerged)], worktree)
                _sh(run, ["git", "commit", "--no-edit"], worktree)

        regenerate(worktree)
        errors = validate(worktree)
        if errors:
            return LandResult("invalid", number, family_id, errors[0][:120])

        dirty = [
            line[3:].strip() for line in _sh(run, ["git", "status", "--porcelain"], worktree)
            .stdout.decode("utf-8", "replace").splitlines() if line.strip()
        ]
        to_stage = [p for p in dirty if p in GENERATED_PATHS]
        if to_stage:
            _sh(run, ["git", "add", "--", *to_stage], worktree)
            _sh(run, ["git", "commit", "-m", f"regenerate scoreboard and site for {family_id} certification"], worktree)

        new_head = _sh(run, ["git", "rev-parse", "HEAD"], worktree).stdout.decode().strip()
        if new_head == head_sha:
            return LandResult("needs_attention", number, family_id, "already synced with main; CI failed on branch")
        _sh(run, ["git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}"], worktree)
        LOG.info("family %s: refreshed PR #%d (%s -> %s)", family_id, number, head_sha[:12], new_head[:12])
        return LandResult("refreshed", number, family_id)
    finally:
        _reset_worktree(run, repo, worktree, None)


def land_once(
    repo: Path | None = None, state: Path | None = None, *, max_steps: int = 5,
    run: Callable = subprocess.run, regenerate: Callable[[Path], None] = _regenerate,
    validate: Callable[[Path], list[str]] = validate_repo,
) -> list[LandResult]:
    """Run up to `max_steps` FIFO landing steps under a non-blocking host lock."""
    repo_path, state_path = repo or repo_root(), state or state_dir()
    with _try_lock(state_path / "locks" / "land.lock") as locked:
        if not locked:
            return [LandResult("busy")]
        results: list[LandResult] = []
        for _ in range(max(1, max_steps)):
            result = _land_one(repo_path, state_path, run=run, regenerate=regenerate, validate=validate)
            results.append(result)
            if result.action != "merged":
                break
        return results


class PrLander:
    """Background daemon helper that syncs and lands certified `factory/family-*` PRs."""

    def __init__(self, queue, *, interval: float = INTERVAL_SECONDS, runner: Callable = land_once) -> None:
        self.queue, self.interval, self._runner = queue, interval, runner
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        self._thread = threading.Thread(target=self._work, name="p90-pr-lander", daemon=True)
        self._thread.start()
        return True

    def _work(self) -> None:
        while not self._stop.wait(self.interval):
            if paused_line(Path(self.queue.directory)) is not None:
                continue
            try:
                self._runner(Path(self.queue.repo), Path(self.queue.directory))
            except Exception as exc:
                LOG.warning("pr lander skipped: %s", type(exc).__name__)
