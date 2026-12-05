"""The attempt budget for skills on O*NET frame tasks (RUBRIC.md item 10).

An attempt is a run of `p90 eval --split heldout` or `p90 certify` on a skill whose manifest
lists O*NET task IDs in `onet_task_ids`. Each run appends a start record to the skill's committed
log research/frame/attempts/<skill>.jsonl before it runs and an end record with its result before
it returns. One file per skill keeps parallel skill branches from conflicting on merge; the budget
reads every file. A task gets at most 3 skill content hashes, and a held-out eval never reruns a hash
already logged for one of its tasks. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ATTEMPTS_DIR = "research/frame/attempts"
LEGACY_LOG = "research/frame/attempts.jsonl"  # read if present; nothing writes it any more
MAX_ATTEMPTS = 3
COMMANDS = ("eval", "certify")
LOG_FILE = re.compile(r"[a-z0-9][a-z0-9-]*\.jsonl")


class AttemptError(Exception):
    """The run would break the attempt budget or cannot be logged; the message says what to fix."""


def onet_task_ids(manifest: dict, skill: str) -> list[str]:
    ids = manifest.get("onet_task_ids", [])
    if not isinstance(ids, list) or not all(isinstance(t, str) and t.isascii() and t.isdigit() for t in ids):
        raise AttemptError(f"FIX: skills/{skill}/manifest.json onet_task_ids must be a list of O*NET Task IDs as digit strings")
    if len(set(ids)) != len(ids):
        raise AttemptError(f"FIX: skills/{skill}/manifest.json lists an O*NET Task ID twice")
    return sorted(ids, key=int)


def skill_sha256(skill_dir: Path) -> str:
    """SHA-256 of "<sha256 of file>  <path>\\n" for every file under the skill, sorted by path."""
    lines = []
    for path in skill_dir.rglob("*"):
        rel = path.relative_to(skill_dir)
        if not path.is_file() or "__pycache__" in rel.parts or path.suffix == ".pyc":
            continue
        lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel.as_posix()}\n")
    return hashlib.sha256("".join(sorted(lines, key=lambda line: line[66:])).encode("utf-8")).hexdigest()


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    from p90.factory.lanes import GIT_SAFE, git_env

    return subprocess.run(["git", *GIT_SAFE, "-C", str(root), *args], capture_output=True, check=False, env=git_env())


def log_name(skill: str) -> str:
    # A skill id with a slash or dots would put its log where no budget check reads it.
    if not LOG_FILE.fullmatch(f"{skill}.jsonl"):
        raise AttemptError(f"FIX: {skill!r} is not a skill id (lowercase letters, digits and hyphens)")
    return f"{ATTEMPTS_DIR}/{skill}.jsonl"


def read_log(root: Path) -> list[dict]:
    """Every record of every skill's log, oldest first."""
    paths = [root / LEGACY_LOG, *sorted((root / ATTEMPTS_DIR).glob("*.jsonl"))]
    rows = []
    for path in paths:
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                raise AttemptError(f"FIX: {name} line {n} is not valid JSON; restore it from git") from None
    return sorted(rows, key=lambda rec: str(rec.get("utc", "")))


def check_logs(root: Path) -> None:
    """Every committed log still exists and starts with its committed bytes, and the folder holds
    only `<skill>.jsonl` logs, so no deleted, cut or renamed log of any skill resets a task's budget."""
    listed = _git(root, "ls-tree", "-r", "--name-only", "HEAD", "--", ATTEMPTS_DIR, LEGACY_LOG)
    for name in listed.stdout.decode().splitlines() if listed.returncode == 0 else []:
        path = root / name
        committed = _git(root, "show", f"HEAD:{name}").stdout.replace(b"\r\n", b"\n")
        current = path.read_bytes().replace(b"\r\n", b"\n") if path.is_file() and not path.is_symlink() else None
        if current is None or not current.startswith(committed):
            raise AttemptError(f"FIX: {name} no longer starts with its committed contents; "
                               "attempt records are never removed or changed (restore it from git)")
    folder = root / ATTEMPTS_DIR
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        if path.is_symlink() or not path.is_file() or not LOG_FILE.fullmatch(path.name):
            raise AttemptError(f"FIX: {ATTEMPTS_DIR}/{path.name} is not a <skill>.jsonl attempt log; "
                               "restore the log it came from or remove it")


def budget_errors(root: Path) -> list[str]:
    """What `p90 verify` checks across every log, so two branches cannot each spend a task's budget."""
    errors, seen = [], {}
    for rec in read_log(root):
        if rec.get("event") != "start":
            continue
        for tid in rec.get("task_ids", []):
            hashes = seen.setdefault(tid, [])
            if rec.get("skill_sha256") in hashes:
                if rec.get("command") == "eval":
                    errors.append(f"O*NET task {tid}: held-out eval reran skill hash {str(rec['skill_sha256'])[:12]}")
            else:
                hashes.append(rec.get("skill_sha256"))
    errors += [f"O*NET task {tid}: {len(h)} skill hashes logged, over {MAX_ATTEMPTS}"
               for tid, h in sorted(seen.items()) if len(h) > MAX_ATTEMPTS]
    return errors


def _check_writable(root: Path, skill: str) -> None:
    name = log_name(skill)
    path = root / name
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8"):
            pass
    except OSError as exc:
        raise AttemptError(f"FIX: cannot write {name} ({exc}); no attempt runs unlogged") from None


def _append(root: Path, record: dict) -> None:
    name = log_name(record["skill"])
    try:
        (root / name).parent.mkdir(parents=True, exist_ok=True)  # a skill's first record makes its folder
        with (root / name).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    except OSError as exc:
        raise AttemptError(f"FIX: cannot write {name} ({exc}); no attempt runs unlogged") from None


def logged_hashes(records: list[dict], task_id: str) -> list[str]:
    """The distinct skill content hashes started on a task, in log order: one per attempt."""
    hashes: list[str] = []
    for rec in records:
        if rec.get("event") == "start" and task_id in rec.get("task_ids", []) and rec.get("skill_sha256") not in hashes:
            hashes.append(rec["skill_sha256"])
    return hashes


def started(root: Path, skill: str, command: str) -> int:
    """How many runs of `command` (eval or certify) were started on `skill` in the logs under `root`: a count only."""
    if command not in COMMANDS:
        raise ValueError(f"command must be one of {COMMANDS}")
    log_name(skill)
    return sum(rec.get("event") == "start" and rec.get("skill") == skill and rec.get("command") == command
               for rec in read_log(root))


def begin(root: Path, skill: str, command: str, model: str | None) -> dict | None:
    """Check the budget and log the start of a run; None when the skill lists no O*NET task."""
    if command not in COMMANDS:
        raise ValueError(f"command must be one of {COMMANDS}")
    log_name(skill)
    skill_dir = root / "skills" / skill
    try:
        manifest = json.loads((skill_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise AttemptError(f"FIX: cannot read skills/{skill}/manifest.json") from None
    ids = onet_task_ids(manifest, skill)
    if not ids:
        return None
    _check_writable(root, skill)
    check_logs(root)
    sha = skill_sha256(skill_dir)
    records = read_log(root)
    attempt: dict[str, int] = {}
    for tid in ids:
        hashes = logged_hashes(records, tid)
        if sha in hashes:
            if command == "eval":
                raise AttemptError(
                    f"FIX: skill content hash {sha[:12]} already ran on O*NET task {tid} (attempt "
                    f"{hashes.index(sha) + 1}); a held-out rerun of an unchanged skill is not allowed "
                    "(RUBRIC.md item 10). Change the skill to start a new attempt."
                )
            attempt[tid] = hashes.index(sha) + 1
        elif len(hashes) >= MAX_ATTEMPTS:
            raise AttemptError(f"FIX: O*NET task {tid} already has {MAX_ATTEMPTS} attempts; "
                               "RUBRIC.md item 10 allows no more")
        else:
            attempt[tid] = len(hashes) + 1
    head = _git(root, "rev-parse", "HEAD")
    record = {
        "event": "start",
        "skill": skill,
        "skill_sha256": sha,
        "task_ids": ids,
        "attempt": attempt,
        "command": command,
        "model": model,
        "commit": head.stdout.decode().strip() if head.returncode == 0 else None,
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _append(root, record)
    return record


def end(root: Path, started: dict | None, result: dict) -> None:
    """Log the result of a run that `begin` started."""
    if started is None:
        return
    _append(root, {
        **{k: started[k] for k in ("skill", "skill_sha256", "task_ids", "attempt", "command", "model", "commit")},
        "event": "end",
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "result": result,
    })
