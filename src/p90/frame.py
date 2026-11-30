"""The pre-registered sampling frame behind the 90% claim (`p90 frame ...`).

The frame is every O*NET task statement that research/frame/RUBRIC.md puts in. Once
frame.jsonl is committed and frozen, its SHA-256 seeds the stratified draw, so the
sample is fixed before anyone sees it. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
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


def cohen_kappa(first: list, second: list) -> float:
    """Cohen's kappa between two labelers over the same items, in the same order."""
    if len(first) != len(second) or not first:
        raise ValueError("kappa needs two equal, non-empty label lists")
    n = len(first)
    observed = sum(x == y for x, y in zip(first, second)) / n
    expected = sum((first.count(v) / n) * (second.count(v) / n) for v in set(first) | set(second))
    if expected == 1:
        return 1.0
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
    quota = allocate({g: len(members) for g, members in groups.items()}, n)
    rng = random.Random(seed)
    sample: list[dict] = []
    for g in sorted(groups):
        sample.extend(rng.sample(sorted(groups[g], key=task_key), quota[g]))
    sample.sort(key=lambda row: (row["group"], task_key(row)))
    return sample, dict(sorted(quota.items()))


def _git(frame_dir: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(frame_dir), *args], capture_output=True, text=True, check=False)


def freeze(frame_dir: Path) -> dict:
    frame = frame_dir / FRAME_FILE
    if not frame.is_file():
        raise FrameError(f"FIX: {frame} does not exist; run `p90 frame reconcile` first")
    if _git(frame_dir, "ls-files", "--error-unmatch", FRAME_FILE).returncode != 0:
        raise FrameError(f"FIX: {FRAME_FILE} is not committed; commit it, then freeze")
    status = _git(frame_dir, "status", "--porcelain", "--", FRAME_FILE)
    if status.returncode != 0 or status.stdout.strip():
        raise FrameError(f"FIX: {FRAME_FILE} has uncommitted changes; commit them, then freeze")
    head = _git(frame_dir, "rev-parse", "HEAD")
    if head.returncode != 0:
        raise FrameError("FIX: could not read the current commit")
    lock = {"frame": FRAME_FILE, "sha256": sha256_file(frame), "commit": head.stdout.strip()}
    write_json(frame_dir / LOCK_FILE, lock)
    return lock


def check_lock(frame_dir: Path) -> dict:
    """The lock when the frame is frozen, unchanged and its commit is an ancestor of HEAD."""
    try:
        lock = json.loads((frame_dir / LOCK_FILE).read_text(encoding="utf-8"))
        if lock["sha256"] != sha256_file(frame_dir / FRAME_FILE):
            raise FrameError(FREEZE_FIRST)
        commit = lock["commit"]
    except (OSError, ValueError, KeyError, TypeError):
        raise FrameError(FREEZE_FIRST) from None
    if not isinstance(commit, str) or _git(frame_dir, "merge-base", "--is-ancestor", commit, "HEAD").returncode != 0:
        raise FrameError(FREEZE_FIRST)
    return lock


def draw(frame_dir: Path, n: int = SAMPLE_SIZE) -> dict:
    lock = check_lock(frame_dir)
    seed = seed_from_sha256(lock["sha256"])
    sample, quota = draw_sample(read_jsonl(frame_dir / FRAME_FILE), n, seed)
    write_jsonl(frame_dir / SAMPLE_FILE, sample)
    meta = {"frame_sha256": lock["sha256"], "frame_commit": lock["commit"], "seed": seed, "n": n, "per_group": quota}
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
    add("freeze", _cmd_freeze, "Pin frame.jsonl's SHA-256 and commit in frame.lock")
    p_d = add("draw", _cmd_draw, "Draw the stratified sample seeded by the frozen frame")
    p_d.add_argument("--n", type=int, default=SAMPLE_SIZE)
