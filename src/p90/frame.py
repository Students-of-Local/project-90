"""The pre-registered sampling frame behind the 90% claim (`p90 frame ...`).

The frame is every O*NET task statement that research/frame/RUBRIC.md puts in. Once
frame.jsonl is committed and frozen once, the SHA-256 of its sorted task IDs seeds the
stratified draw, so the sample is fixed before anyone sees it. Every hash is taken over
committed git blobs. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

from p90.schema import repo_root

FRAME_FILE = "frame.jsonl"
LOCK_FILE = "frame.lock"
SAMPLE_FILE = "sample.jsonl"
SAMPLE_META_FILE = "sample.meta.json"
SAMPLE_SIZE = 1500
FREEZE_FIRST = "freeze the frame first"
# The draw only trusts a lock that is already public on this ref.
PUBLISHED_REF = "origin/main"
COMMIT_RE = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
Z95 = NormalDist().inv_cdf(0.975)


class FrameError(Exception):
    """A frame step cannot run; the message says what to fix."""


def default_frame_dir() -> Path:
    return repo_root() / "research" / "frame"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def seed_from_sha256(hex_digest: str) -> int:
    return int(hex_digest, 16) % 2**63


def ids_sha256(task_ids: list[str]) -> str:
    """SHA-256 of the task IDs in ascending numeric order, each followed by a line feed (frame membership only)."""
    if not all(isinstance(t, str) and t.isdigit() and t.isascii() for t in task_ids):
        raise FrameError("FIX: every task_id must be a string of digits")
    ordered = sorted(task_ids, key=lambda t: (int(t), t))
    if len(set(ordered)) != len(ordered):
        raise FrameError("FIX: a task_id appears twice")
    return hashlib.sha256("".join(f"{t}\n" for t in ordered).encode("ascii")).hexdigest()


def rank(seed: int, task_id: str) -> str:
    """A task's draw rank: the SHA-256 hex digest of the ASCII string "<seed>:<task_id>"."""
    return hashlib.sha256(f"{seed}:{task_id}".encode("ascii")).hexdigest()


def ranked(rows: list[dict], seed: int) -> list[dict]:
    return sorted(rows, key=lambda row: (rank(seed, row["task_id"]), task_key(row)))


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def task_key(row: dict) -> tuple[int, str]:
    return int(row["task_id"]), row["task_id"]


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """The Wilson score interval for k successes in n trials."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError(f"need 0 <= k <= n and n > 0, got k={k} n={n}")
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - margin), min(1.0, center + margin)


def cohen_kappa(first: list, second: list) -> float | None:
    """Cohen's kappa between two labelers over the same items, in the same order.

    None when both labelers used one and the same single class: chance agreement is then
    1 and kappa is undefined (published as "undefined (one class)").
    """
    if len(first) != len(second) or not first:
        raise ValueError("kappa needs two equal, non-empty label lists")
    n = len(first)
    observed = sum(x == y for x, y in zip(first, second)) / n
    expected = sum((first.count(v) / n) * (second.count(v) / n) for v in set(first) | set(second))
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation with largest-remainder rounding; ties go to the lower group code."""
    total = sum(sizes.values())
    if not 0 < n <= total:
        raise FrameError(f"cannot draw {n} from a frame of {total}")
    exact = {g: Fraction(n * size, total) for g, size in sizes.items()}
    quota = {g: math.floor(q) for g, q in exact.items()}
    short = n - sum(quota.values())
    for g in sorted(exact, key=lambda g: (-(exact[g] - quota[g]), g))[:short]:
        quota[g] += 1
    return quota


def draw_sample(rows: list[dict], n: int, seed: int) -> tuple[list[dict], dict[str, int]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    if len(rows) <= n:
        # Pre-registered: a frame of n tasks or fewer is used whole.
        quota = {g: len(members) for g, members in groups.items()}
        sample = list(rows)
    else:
        quota = allocate({g: len(members) for g, members in groups.items()}, n)
        sample = []
        for g in sorted(groups):
            sample.extend(ranked(groups[g], seed)[:quota[g]])
    sample.sort(key=lambda row: (row["group"], task_key(row)))
    return sample, dict(sorted(quota.items()))


def _git(frame_dir: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(frame_dir), *args], capture_output=True, text=True, check=False)


def committed_blob(frame_dir: Path, name: str, rev: str = "HEAD") -> bytes | None:
    """The bytes git stores for `name` (relative to frame_dir) at `rev`, or None."""
    res = subprocess.run(["git", "-C", str(frame_dir), "show", f"{rev}:./{name}"], capture_output=True, check=False)
    return res.stdout if res.returncode == 0 else None


def require_committed(frame_dir: Path, name: str) -> bytes:
    """The committed blob of `name` at HEAD; refuses when it is untracked or changed in the working tree."""
    if _git(frame_dir, "ls-files", "--error-unmatch", "--", name).returncode != 0:
        raise FrameError(f"FIX: {name} is not committed; commit it first")
    # Content compare against HEAD, so a CRLF checkout of an LF blob is not "changed".
    if _git(frame_dir, "diff", "--quiet", "HEAD", "--", name).returncode != 0:
        raise FrameError(f"FIX: {name} has uncommitted changes; commit them first")
    blob = committed_blob(frame_dir, name)
    if blob is None:
        raise FrameError(f"FIX: {name} is not in the current commit; commit it first")
    return blob


def commits_touching(frame_dir: Path, name: str, *revs: str) -> list[str]:
    res = _git(frame_dir, "log", "--format=%H", *revs, "--", name)
    return res.stdout.split() if res.returncode == 0 else []


def is_ancestor(frame_dir: Path, older: str, newer: str) -> bool:
    return _git(frame_dir, "merge-base", "--is-ancestor", older, newer).returncode == 0


def rows_from_blob(blob: bytes) -> list[dict]:
    return [json.loads(line) for line in blob.decode("utf-8").splitlines() if line.strip()]


def freeze(frame_dir: Path) -> dict:
    frame = frame_dir / FRAME_FILE
    if not frame.is_file():
        raise FrameError(f"FIX: {frame} does not exist; run `p90 frame reconcile` first")
    blob = require_committed(frame_dir, FRAME_FILE)
    earlier = commits_touching(frame_dir, LOCK_FILE, "--all")
    if earlier:
        raise FrameError(f"FIX: {LOCK_FILE} already exists in git history (commit {earlier[-1][:12]}); "
                         "the frame freezes once and is never re-frozen")
    rows = rows_from_blob(blob)
    if not rows:
        raise FrameError(f"FIX: {FRAME_FILE} has no tasks")
    head = _git(frame_dir, "rev-parse", "HEAD")
    if head.returncode != 0:
        raise FrameError("FIX: could not read the current commit")
    lock = {
        "frame": FRAME_FILE,
        "sha256": hashlib.sha256(blob).hexdigest(),
        "ids_sha256": ids_sha256([row["task_id"] for row in rows]),
        "tasks": len(rows),
        "commit": head.stdout.strip(),
    }
    write_json(frame_dir / LOCK_FILE, lock)
    return lock


def _not_frozen(why: str) -> FrameError:
    return FrameError(f"{FREEZE_FIRST}: {why}")


def check_lock(frame_dir: Path) -> tuple[dict, list[dict]]:
    """The lock and the frozen frame rows, when the lock is committed, public and matches the frame.

    The lock must be committed and unchanged, touched by exactly one commit on PUBLISHED_REF,
    and that commit must be in HEAD's history. The locked commit must come before it, its
    frame blob must have the locked hashes, and frame.jsonl must not have changed since.
    """
    if not (frame_dir / LOCK_FILE).is_file():
        raise FrameError(FREEZE_FIRST)
    try:
        blob = require_committed(frame_dir, LOCK_FILE)
    except FrameError:
        raise _not_frozen(f"{LOCK_FILE} is not committed or has uncommitted changes") from None
    try:
        lock = json.loads(blob)
        sha, ids_sha, commit = lock["sha256"], lock["ids_sha256"], lock["commit"]
        if not all(isinstance(v, str) for v in (sha, ids_sha, commit)) or not COMMIT_RE.fullmatch(commit):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise _not_frozen(f"{LOCK_FILE} is not a valid lock") from None
    if _git(frame_dir, "rev-parse", "--verify", "-q", f"{PUBLISHED_REF}^{{commit}}").returncode != 0:
        raise _not_frozen(f"{PUBLISHED_REF} is missing; fetch it")
    published = commits_touching(frame_dir, LOCK_FILE, PUBLISHED_REF)
    if len(published) != 1:
        raise _not_frozen(f"{len(published)} commits on {PUBLISHED_REF} touch {LOCK_FILE}; "
                          f"it must be committed once and merged to {PUBLISHED_REF}")
    lock_commit = published[0]
    if not is_ancestor(frame_dir, lock_commit, "HEAD") or committed_blob(frame_dir, LOCK_FILE, lock_commit) != blob:
        raise _not_frozen(f"{LOCK_FILE} here is not the one on {PUBLISHED_REF}")
    if not is_ancestor(frame_dir, commit, lock_commit) or commit == lock_commit:
        raise _not_frozen(f"the locked commit {commit[:12]} is not an ancestor of the lock commit {lock_commit[:12]}")
    frozen = committed_blob(frame_dir, FRAME_FILE, commit)
    if frozen is None or hashlib.sha256(frozen).hexdigest() != sha:
        raise _not_frozen(f"the frame at the locked commit {commit[:12]} does not match the locked sha256")
    rows = rows_from_blob(frozen)
    if ids_sha256([row["task_id"] for row in rows]) != ids_sha:
        raise _not_frozen("the locked ids_sha256 does not match the frame at the locked commit")
    try:
        current = require_committed(frame_dir, FRAME_FILE)
    except FrameError:
        raise _not_frozen(f"{FRAME_FILE} is not committed or has uncommitted changes") from None
    if current != frozen:
        raise _not_frozen(f"{FRAME_FILE} changed after the freeze")
    return lock, rows


def draw(frame_dir: Path, n: int = SAMPLE_SIZE) -> dict:
    if n != SAMPLE_SIZE and frame_dir.resolve() == default_frame_dir().resolve():
        raise FrameError(f"FIX: the real frame draws exactly {SAMPLE_SIZE} tasks (RUBRIC.md item 8); drop --n")
    lock, rows = check_lock(frame_dir)
    seed = seed_from_sha256(lock["ids_sha256"])
    sample, quota = draw_sample(rows, n, seed)
    write_jsonl(frame_dir / SAMPLE_FILE, sample)
    meta = {
        "frame_sha256": lock["sha256"],
        "frame_ids_sha256": lock["ids_sha256"],
        "frame_commit": lock["commit"],
        "seed": seed,
        "n": len(sample),
        "whole_frame": len(rows) <= n,
        "per_group": quota,
    }
    write_json(frame_dir / SAMPLE_META_FILE, meta)
    return meta


def _frame_dir(args: argparse.Namespace) -> Path:
    return Path(args.frame_dir) if args.frame_dir else default_frame_dir()


def _cmd_wilson(args: argparse.Namespace) -> int:
    try:
        low, high = wilson(args.k, args.n)
    except ValueError as exc:
        raise FrameError(f"FIX: {exc}") from None
    verdict = "holds" if low >= 0.90 else "does not hold"
    print(f"k={args.k} n={args.n} share={args.k / args.n:.4f} 95% Wilson [{low:.4f}, {high:.4f}]")
    print(f"90% claim {verdict} (needs lower bound >= 0.90)")
    return 0


def _cmd_freeze(args: argparse.Namespace) -> int:
    lock = freeze(_frame_dir(args))
    print(f"frozen {lock['frame']} sha256={lock['sha256']} commit={lock['commit']}")
    print(f"commit {LOCK_FILE} next; `p90 frame draw` reads it")
    return 0


def _cmd_draw(args: argparse.Namespace) -> int:
    meta = draw(_frame_dir(args), args.n)
    print(f"drew {meta['n']} tasks with seed {meta['seed']} from frame sha256={meta['frame_sha256']}")
    for group, count in meta["per_group"].items():
        print(f"  {group}: {count}")
    return 0


def _run(func):
    def wrapped(args: argparse.Namespace) -> int:
        try:
            return func(args)
        except FrameError as exc:
            print(exc, file=sys.stderr)
            return 1

    return wrapped


def register(sub: argparse._SubParsersAction) -> None:
    """Add `p90 frame ...` to the main parser."""
    p_frame = sub.add_parser("frame", help="Build, freeze and sample the pre-registered task frame")
    fsub = p_frame.add_subparsers(dest="frame_cmd", required=True)

    def add(name: str, func, help_text: str) -> argparse.ArgumentParser:
        p = fsub.add_parser(name, help=help_text)
        p.add_argument("--frame-dir", default=None, help="Frame directory (default: research/frame)")
        p.set_defaults(func=_run(func))
        return p

    p_w = add("wilson", _cmd_wilson, "Print the 95%% Wilson interval for k of n")
    p_w.add_argument("--k", type=int, required=True)
    p_w.add_argument("--n", type=int, required=True)
    add("freeze", _cmd_freeze, "Pin frame.jsonl's hashes and commit in frame.lock (once)")
    p_d = add("draw", _cmd_draw, "Draw the stratified sample seeded by the frozen frame's task IDs")
    p_d.add_argument("--n", type=int, default=SAMPLE_SIZE, help=f"Sample size; the real frame accepts only {SAMPLE_SIZE}")
