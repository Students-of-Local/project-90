"""The pre-registered sampling frame behind the 90% claim (`p90 frame ...`).

The frame is every O*NET task statement that research/frame/RUBRIC.md puts in. Once
frame.jsonl is committed and frozen once, and the lock is merged to main, the stratified
draw is seeded by the lock commit and a drand beacon round published at least a minute
after that merge (RUBRIC.md item 8), so nobody can compute the sample before the lock is
public. Every hash is taken over committed git blobs. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist
from typing import Callable

from p90.schema import repo_root

SOURCE_FILE = "source.json"
RUBRIC_FILE = "RUBRIC.md"
RUBRIC_BEGIN = "<!-- rubric:begin -->"
RUBRIC_END = "<!-- rubric:end -->"
LABELS_DIR = "labels"
MANIFEST_FILE = "manifest.json"
KAPPA_UNDEFINED = "undefined (one class)"
DISAGREEMENTS_FILE = "disagreements.jsonl"
FRAME_META_FILE = "frame.meta.json"
FRAME_FILE = "frame.jsonl"
LOCK_FILE = "frame.lock"
SAMPLE_FILE = "sample.jsonl"
SAMPLE_META_FILE = "sample.meta.json"
SAMPLE_SIZE = 1500
FREEZE_FIRST = "freeze the frame first"
# The draw only trusts a lock that is already public on this ref.
PUBLISHED_REF = "origin/main"
COMMIT_RE = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
HEX_RE = re.compile(r"(?:[0-9a-f]{2})+")
# RUBRIC.md item 8: the drand quicknet chain, the relays read and the delay after the merge.
DRAND_CHAIN = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
DRAND_GENESIS = 1692803367
DRAND_PERIOD = 3
DRAND_RELAYS = ("https://api.drand.sh", "https://drand.cloudflare.com")
BEACON_DELAY = 60
GITHUB_REMOTE_RE = re.compile(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$")
Z95 = NormalDist().inv_cdf(0.975)
RECHECK_SIZE = 200
MAX_TOKENS = 400
# Pre-registered in RUBRIC.md: who labels, with which model.
LABELERS = {
    "haiku": "claude-haiku-5-5",
    "flashlite": "gemini-3.1-flash-lite",
    "adjudicator": "claude-sonnet-5-5",
    "recheck": "claude-sonnet-5-5",
}
FIRST_PASS = ("haiku", "flashlite")
LABEL_KEYS = ("task_id", "a", "b", "c", "in_frame", "reason")
# What a labeler's file stores in place of a label when every try failed and at least one was a refusal.
REFUSAL_KEYS = ("task_id", "refused", "tries")
MAX_ATTEMPTS = 12  # the retry cap (RUBRIC.md item 2): tries per statement before failed.jsonl or a refusal record
MAX_REASON = 300
# The label's shape as a JSON schema. Claude labelers get it as a structured output format, so the API
# returns exactly these fields as valid JSON; check_label still checks the rest (task_id, in_frame, reason).
LABEL_SCHEMA = {
    "type": "object",
    "properties": {key: {"type": "string" if key in ("task_id", "reason") else "boolean"} for key in LABEL_KEYS},
    "required": list(LABEL_KEYS),
    "additionalProperties": False,
}
CSV_COLUMNS = ("O*NET-SOC Code", "Title", "Task ID", "Task")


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


def check_lock(frame_dir: Path) -> tuple[dict, list[dict], str]:
    """The lock, the frozen frame rows and the lock commit, when the lock is committed, public and matches.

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
    if _git(frame_dir, "rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        # A shallow root commit shows every file as added there, which would pass for the lock commit.
        raise FrameError("FIX: history too shallow; fetch full history (git fetch --unshallow)")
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
    return lock, rows, lock_commit


def utc_now() -> float:
    return time.time()


def round_time(r: int) -> int:
    """The Unix time drand quicknet publishes round r."""
    return DRAND_GENESIS + DRAND_PERIOD * (r - 1)


def first_round_at_or_after(ts: int) -> int:
    if ts <= DRAND_GENESIS:
        return 1
    return -(-(ts - DRAND_GENESIS) // DRAND_PERIOD) + 1


def iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(text: object) -> int:
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        if when.tzinfo is None:
            raise ValueError
    except ValueError:
        raise FrameError(f"FIX: GitHub gave a merged_at that is not a UTC time: {text!r}") from None
    return int(when.timestamp())


def github_repo(frame_dir: Path) -> str:
    url = _git(frame_dir, "remote", "get-url", "origin").stdout.strip()
    match = GITHUB_REMOTE_RE.search(url)
    if match is None:
        raise FrameError(f"FIX: origin {url!r} is not a GitHub repository; the draw needs the lock's pull request")
    return f"{match.group(1)}/{match.group(2)}"


def github_pulls(frame_dir: Path, commit: str) -> list[dict]:
    """The pull requests GitHub associates with `commit` (gh api .../commits/<commit>/pulls)."""
    res = subprocess.run(["gh", "api", f"repos/{github_repo(frame_dir)}/commits/{commit}/pulls"],
                         capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise FrameError(f"FIX: could not ask GitHub which pull request merged {commit[:12]}: {res.stderr.strip()}")
    pulls = json.loads(res.stdout)
    if not isinstance(pulls, list):
        raise FrameError("FIX: GitHub did not return a list of pull requests")
    return pulls


def fetch_json(url: str) -> dict | None:
    """GET a drand relay URL; None when the round is not published there yet."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "p90-frame-draw"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 425):
            return None
        raise FrameError(f"FIX: {url} answered HTTP {exc.code}; try the draw again") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise FrameError(f"FIX: could not read {url}: {exc}") from None


def lock_merge(frame_dir: Path, lock_commit: str, pulls: Callable[[Path, str], list[dict]]) -> tuple[int, int]:
    """(merged_at Unix time, PR number) of the earliest merged pull request into main that holds the lock commit."""
    branch = PUBLISHED_REF.split("/", 1)[1]
    merged = [pr for pr in pulls(frame_dir, lock_commit)
              if isinstance(pr, dict) and pr.get("merged_at") and (pr.get("base") or {}).get("ref") == branch]
    if not merged:
        raise FrameError(f"FIX: the lock commit {lock_commit[:12]} reached {branch} without a merged pull request; "
                         f"RUBRIC.md item 8 times the beacon from the merge, so the lock must land by pull request")
    first = min(merged, key=lambda pr: (parse_utc(pr["merged_at"]), pr.get("number", 0)))
    return parse_utc(first["merged_at"]), int(first["number"])


def beacon(frame_dir: Path, lock_commit: str, *, pulls: Callable[[Path, str], list[dict]] | None = None,
           fetch: Callable[[str], dict | None] | None = None, now: Callable[[], float] | None = None) -> dict:
    """The drand round that seeds the draw (RUBRIC.md item 8b, 8c), read from every relay and cross-checked."""
    pulls, fetch, now = pulls or github_pulls, fetch or fetch_json, now or utc_now
    merged_at, number = lock_merge(frame_dir, lock_commit, pulls)
    r = first_round_at_or_after(merged_at + BEACON_DELAY)
    not_yet = FrameError(f"round {r} not yet published; draw after {iso_utc(round_time(r))}")
    if now() < round_time(r):
        raise not_yet
    seen = []
    for relay in DRAND_RELAYS:
        url = f"{relay}/{DRAND_CHAIN}/public/{r}"
        got = fetch(url)
        if got is None:
            raise not_yet
        if not isinstance(got, dict):
            got = {}
        rand, sig = got.get("randomness"), got.get("signature")
        if got.get("round") != r or not all(isinstance(v, str) and HEX_RE.fullmatch(v) for v in (rand, sig)):
            raise FrameError(f"FIX: {url} did not return round {r} with hex randomness and signature")
        if hashlib.sha256(bytes.fromhex(sig)).hexdigest() != rand:
            raise FrameError(f"FIX: {url} returned randomness that is not the SHA-256 of its signature")
        seen.append((rand, sig))
    if len(set(seen)) != 1:
        raise FrameError(f"FIX: the relays disagree on round {r}; do not draw until they agree")
    return {
        "chain_hash": DRAND_CHAIN,
        "pull_request": number,
        "merged_at": iso_utc(merged_at),
        "delay_s": BEACON_DELAY,
        "round": r,
        "round_time": iso_utc(round_time(r)),
        "randomness": seen[0][0],
        "signature": seen[0][1],
        "relays": list(DRAND_RELAYS),
    }


def seed_sha256(lock_commit: str, randomness: str) -> str:
    """RUBRIC.md item 8d: SHA-256 of the lock commit hex followed directly by the beacon randomness hex."""
    return hashlib.sha256(f"{lock_commit}{randomness}".encode("ascii")).hexdigest()


def draw(frame_dir: Path, n: int = SAMPLE_SIZE, *, pulls: Callable[[Path, str], list[dict]] | None = None,
         fetch: Callable[[str], dict | None] | None = None, now: Callable[[], float] | None = None) -> dict:
    """Draw the sample. `pulls`, `fetch` and `now` replace GitHub, the drand relays and the clock (tests)."""
    if n != SAMPLE_SIZE and frame_dir.resolve() == default_frame_dir().resolve():
        raise FrameError(f"FIX: the real frame draws exactly {SAMPLE_SIZE} tasks (RUBRIC.md item 8); drop --n")
    lock, rows, lock_commit = check_lock(frame_dir)
    round_info = beacon(frame_dir, lock_commit, pulls=pulls, fetch=fetch, now=now)
    seed_hex = seed_sha256(lock_commit, round_info["randomness"])
    seed = seed_from_sha256(seed_hex)
    sample, quota = draw_sample(rows, n, seed)
    write_jsonl(frame_dir / SAMPLE_FILE, sample)
    meta = {
        "frame_sha256": lock["sha256"],
        "frame_ids_sha256": lock["ids_sha256"],
        "frame_commit": lock["commit"],
        "lock_commit": lock_commit,
        "beacon": round_info,
        "seed_sha256": seed_hex,
        "seed": seed,
        "n": len(sample),
        "whole_frame": len(rows) <= n,
        "per_group": quota,
    }
    write_json(frame_dir / SAMPLE_META_FILE, meta)
    return meta


def read_source(frame_dir: Path) -> dict:
    try:
        src = json.loads((frame_dir / SOURCE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FrameError(f"FIX: cannot read the source pin {frame_dir / SOURCE_FILE}: {exc}") from None
    missing = [k for k in ("version", "url", "sha256", "statements", "file") if k not in src]
    if missing:
        raise FrameError(f"FIX: the source pin {frame_dir / SOURCE_FILE} lacks {', '.join(missing)}")
    return src


def fetch(frame_dir: Path, opener=urllib.request.urlopen) -> tuple[Path, str]:
    """Download the pinned O*NET file if it is missing; either way, prove its SHA-256."""
    src = read_source(frame_dir)
    dest = frame_dir / src["file"]
    if dest.is_file():
        got = sha256_file(dest)
        if got != src["sha256"]:
            raise FrameError(f"FIX: {dest} has sha256 {got}, pinned {src['sha256']}; delete it and fetch again")
        return dest, "verified"
    if not src["url"].startswith("https://"):
        raise FrameError(f"FIX: the pinned url must be https, got {src['url']}")
    part = dest.with_name(dest.name + ".part")
    part.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(src["url"], headers={"User-Agent": "p90-frame-fetch"})
    with opener(request, timeout=60) as resp, part.open("wb") as fh:
        for block in iter(lambda: resp.read(1 << 20), b""):
            fh.write(block)
    got = sha256_file(part)
    if got != src["sha256"]:
        part.unlink()
        raise FrameError(
            f"FIX: downloaded sha256 {got} does not match the pin {src['sha256']}; the upstream file changed, "
            "and the pin may only change by re-registering the frame"
        )
    part.replace(dest)
    return dest, "downloaded"


def load_population(frame_dir: Path) -> tuple[list[dict], dict]:
    """Every pinned task statement as {task_id, soc, group, title, task}, sorted by task ID."""
    src = read_source(frame_dir)
    path = frame_dir / src["file"]
    if not path.is_file() or sha256_file(path) != src["sha256"]:
        raise FrameError(f"FIX: {path} is missing or not the pinned file; run `p90 frame fetch`")
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [col for col in CSV_COLUMNS if col not in (reader.fieldnames or [])]
        if missing:
            raise FrameError(f"FIX: {path} lacks columns {missing}")
        rows = [
            {"task_id": r["Task ID"], "soc": r["O*NET-SOC Code"], "group": r["O*NET-SOC Code"][:2],
             "title": r["Title"], "task": r["Task"]}
            for r in reader
        ]
    ids = [row["task_id"] for row in rows]
    if not all(i.isdigit() for i in ids) or len(set(ids)) != len(ids):
        raise FrameError(f"FIX: {path} has a non-numeric or repeated Task ID")
    if len(rows) != src["statements"]:
        raise FrameError(f"FIX: {path} has {len(rows)} statements, the pin says {src['statements']}")
    return sorted(rows, key=task_key), src


def rubric_block(text: str, where: object) -> str:
    """The labeler text between the rubric markers."""
    start, end = text.find(RUBRIC_BEGIN), text.find(RUBRIC_END)
    if start < 0 or end < start:
        raise FrameError(f"FIX: {where} lacks the {RUBRIC_BEGIN} ... {RUBRIC_END} block")
    return text[start + len(RUBRIC_BEGIN):end].strip("\n")


def rubric_text(path: Path) -> str:
    return rubric_block(path.read_text(encoding="utf-8"), path)


def committed_rubric(frame_dir: Path) -> tuple[str, str]:
    """(labeler text, SHA-256 of the committed RUBRIC.md blob). The only rubric any labeler sees."""
    blob = require_committed(frame_dir, RUBRIC_FILE)
    text = blob.decode("utf-8")
    if "\r" in text:
        raise FrameError(f"FIX: the committed {RUBRIC_FILE} has CR characters; commit it with LF line endings")
    return rubric_block(text, frame_dir / RUBRIC_FILE), hashlib.sha256(blob).hexdigest()


def recheck_ids(population: list[dict], source_sha256: str) -> list[str]:
    """The 200 statements for the blind second pass: lowest rank under the pinned source file's seed."""
    seed = seed_from_sha256(source_sha256)
    chosen = ranked(population, seed)[:RECHECK_SIZE]
    return sorted((row["task_id"] for row in chosen), key=int)


def statement_text(row: dict) -> str:
    return f"Task ID: {row['task_id']}\nOccupation: {row['title']} (O*NET-SOC {row['soc']})\nTask statement: {row['task']}"


def prompt_row(labeler: str, row: dict, rubric: str, user: str) -> dict:
    return {
        "custom_id": f"{labeler}-{row['task_id']}",
        "labeler": labeler,
        "model": LABELERS[labeler],
        "task_id": row["task_id"],
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "system": rubric,
        "user": user,
    }


def label_path(frame_dir: Path, labeler: str) -> Path:
    return frame_dir / LABELS_DIR / f"{labeler}.jsonl"


def load_labels(frame_dir: Path, labeler: str) -> dict[str, dict]:
    path = label_path(frame_dir, labeler)
    return {row["task_id"]: row for row in read_jsonl(path)} if path.is_file() else {}


def first_pass(frame_dir: Path, population: list[dict]) -> tuple[dict, dict]:
    """Both first-pass label sets, refusing until each covers every statement."""
    sets = []
    for labeler in FIRST_PASS:
        labels = load_labels(frame_dir, labeler)
        missing = [row["task_id"] for row in population if row["task_id"] not in labels]
        if missing:
            raise FrameError(f"FIX: {labeler} has no label for {len(missing)} statements (first: {missing[0]}); ingest them first")
        sets.append(labels)
    return sets[0], sets[1]


def is_refusal(row: dict) -> bool:
    return "refused" in row


def disagreements(first: dict, second: dict) -> list[str]:
    """Statements for the adjudicator: a refusal record on either side, or two labels that differ on in_frame."""
    return sorted((t for t in first if is_refusal(first[t]) or is_refusal(second[t])
                   or first[t]["in_frame"] != second[t]["in_frame"]), key=int)


def requested_ids(frame_dir: Path, labeler: str, population: list[dict], source_sha256: str) -> list[str]:
    """The task IDs a labeler is asked about, in task order."""
    if labeler in FIRST_PASS:
        return [row["task_id"] for row in population]
    if labeler == "recheck":
        return recheck_ids(population, source_sha256)
    return disagreements(*first_pass(frame_dir, population))


def _verdict(label: dict) -> str:
    return json.dumps({k: label[k] for k in LABEL_KEYS[1:]}, ensure_ascii=False)


def haiku_first(task_id: str) -> bool:
    """Adjudicator order: haiku's label is shown first when SHA-256 of the task ID starts with an even byte."""
    return hashlib.sha256(task_id.encode("ascii")).digest()[0] % 2 == 0


def build_prompts(frame_dir: Path, labeler: str) -> list[dict]:
    population, src = load_population(frame_dir)
    rubric, _ = committed_rubric(frame_dir)
    by_id = {row["task_id"]: row for row in population}
    wanted = requested_ids(frame_dir, labeler, population, src["sha256"])
    if labeler != "adjudicator":
        return [prompt_row(labeler, by_id[t], rubric, statement_text(by_id[t])) for t in wanted]
    first, second = first_pass(frame_dir, population)
    rows = []
    for t in wanted:
        pair = (first[t], second[t]) if haiku_first(t) else (second[t], first[t])
        shown = [row for row in pair if not is_refusal(row)]  # a refusal record is never shown
        if len(shown) == 2:
            head = (f"Two labelers disagree on this task. Their labels:\n"
                    f"Labeler 1: {_verdict(shown[0])}\nLabeler 2: {_verdict(shown[1])}\n")
        elif shown:
            head = f"One labeler gave no label for this task. The other labeler's label:\nLabeler 1: {_verdict(shown[0])}\n"
        else:
            head = "Neither labeler gave a label for this task.\n"
        rows.append(prompt_row(labeler, by_id[t], rubric, (
            f"{statement_text(by_id[t])}\n\n{head}Apply the rubric yourself and give your own label in the same format."
        )))
    return rows


def check_label(obj: object, allowed: set[str], labeler: str) -> str | None:
    """None when `obj` is a valid label for this labeler, else what to fix."""
    if not isinstance(obj, dict):
        return "not a JSON object"
    for key in LABEL_KEYS:
        if key not in obj:
            return f'missing field "{key}"'
    for key in obj:
        if key not in LABEL_KEYS:
            return f'unknown field "{key}"; a label has exactly {", ".join(LABEL_KEYS)}'
    tid = obj["task_id"]
    if not isinstance(tid, str) or not tid.isdigit():
        return f"task_id must be the Task ID as a string of digits, got {json.dumps(tid)}"
    if tid not in allowed:
        return f'task_id "{tid}" was not requested from {labeler}'
    for key in ("a", "b", "c", "in_frame"):
        if not isinstance(obj[key], bool):
            return f'field "{key}" must be true or false, got {json.dumps(obj[key])}'
    if obj["in_frame"] != (obj["a"] and obj["b"] and obj["c"]):
        return "in_frame must equal a and b and c"
    reason = obj["reason"]
    if not isinstance(reason, str) or not reason.strip() or len(reason) > MAX_REASON or "\n" in reason:
        return f"reason must be one line of 1 to {MAX_REASON} characters"
    return None


def check_refusal(obj: object, allowed: set[str], labeler: str) -> str | None:
    """None when `obj` is a valid refusal record for this labeler, else what to fix."""
    if not isinstance(obj, dict):
        return "not a JSON object"
    if set(obj) != set(REFUSAL_KEYS):
        return f"a refusal record has exactly {', '.join(REFUSAL_KEYS)}"
    tid = obj["task_id"]
    if not isinstance(tid, str) or not tid.isdigit():
        return f"task_id must be the Task ID as a string of digits, got {json.dumps(tid)}"
    if tid not in allowed:
        return f'task_id "{tid}" was not requested from {labeler}'
    refused, tries = obj["refused"], obj["tries"]
    if any(not isinstance(v, int) or isinstance(v, bool) for v in (refused, tries)) or not 1 <= refused <= tries:
        return "refused and tries must be whole numbers with 1 <= refused <= tries"
    if tries != MAX_ATTEMPTS:
        return f"tries must be {MAX_ATTEMPTS}, the retry cap; a refusal record is stored only at the cap"
    return None


def manifest_path(frame_dir: Path) -> Path:
    return frame_dir / LABELS_DIR / MANIFEST_FILE


def parse_manifest(text: str | bytes | None) -> dict:
    """labels/manifest.json: per labeler, the rubric SHA-256 it labeled under and its label file's SHA-256."""
    if text is None:
        return {"rubric_sha256": {}, "labels_sha256": {}}
    try:
        data = json.loads(text)
        if set(data) != {"rubric_sha256", "labels_sha256"} or not all(
            isinstance(v, dict) and all(isinstance(x, str) for x in v.values()) for v in data.values()
        ):
            raise ValueError
    except (ValueError, TypeError):
        raise FrameError(f"FIX: {LABELS_DIR}/{MANIFEST_FILE} is not a valid label manifest") from None
    return data


def check_rubric_unchanged(manifest: dict, rubric_sha: str) -> None:
    for labeler, recorded in sorted(manifest["rubric_sha256"].items()):
        if recorded != rubric_sha:
            raise FrameError(
                f"FIX: {RUBRIC_FILE} changed after the first label ({labeler} labeled under {recorded[:12]}, "
                f"it is now {rubric_sha[:12]}); every label is void and labeling starts over"
            )


def ingest(frame_dir: Path, labeler: str, results: Path) -> tuple[int, int, list[str]]:
    """Store every valid label; (added, already present, FIX lines for rejected rows)."""
    population, src = load_population(frame_dir)
    _, rubric_sha = committed_rubric(frame_dir)
    mpath = manifest_path(frame_dir)
    manifest = parse_manifest(mpath.read_bytes() if mpath.is_file() else None)
    check_rubric_unchanged(manifest, rubric_sha)
    path = label_path(frame_dir, labeler)
    recorded = manifest["labels_sha256"].get(labeler)
    if recorded is None and path.exists():
        raise FrameError(f"FIX: {path} exists but ingest never wrote it; labels enter only through ingest")
    if recorded is not None and (not path.is_file() or sha256_file(path) != recorded):
        raise FrameError(f"FIX: {path} changed outside ingest; stored labels are never replaced or removed")
    allowed = set(requested_ids(frame_dir, labeler, population, src["sha256"]))
    stored = load_labels(frame_dir, labeler)
    seen: set[str] = set()
    added = present = 0
    fixes: list[str] = []
    for n, line in enumerate(results.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            fixes.append(f"FIX: line {n}: not valid JSON")
            continue
        check = check_refusal if isinstance(obj, dict) and is_refusal(obj) else check_label
        problem = check(obj, allowed, labeler)
        if problem is None and obj["task_id"] in seen:
            problem = f'task_id "{obj["task_id"]}" appears twice in this file'
        if problem is None and obj["task_id"] in stored and stored[obj["task_id"]] != obj:
            problem = (f'{labeler} already stored a different label or refusal record for task_id "{obj["task_id"]}"; '
                       "labels are never re-rolled")
        if problem:
            fixes.append(f"FIX: line {n}: {problem}")
            continue
        seen.add(obj["task_id"])
        if obj["task_id"] in stored:
            present += 1
        else:
            stored[obj["task_id"]] = obj
            added += 1
    write_jsonl(path, sorted(stored.values(), key=task_key))
    manifest["rubric_sha256"][labeler] = rubric_sha
    manifest["labels_sha256"][labeler] = sha256_file(path)
    write_json(mpath, manifest)
    return added, present, fixes


def _counts(rows: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row["group"]] += 1
    return dict(sorted(counts.items()))


def check_append_only(frame_dir: Path, name: str) -> None:
    """Refuse when any commit in HEAD's history dropped or changed a label already stored in `name`."""
    previous: dict | None = None
    for commit in reversed(commits_touching(frame_dir, name, "HEAD")):
        blob = committed_blob(frame_dir, name, commit)
        if blob is None:
            raise FrameError(f"FIX: commit {commit[:12]} deleted {name}; stored labels are never removed")
        current = {row["task_id"]: row for row in rows_from_blob(blob)}
        if previous is not None:
            lost = sorted((t for t, row in previous.items() if current.get(t) != row), key=int)
            if lost:
                raise FrameError(f"FIX: commit {commit[:12]} changed or dropped {len(lost)} stored labels in {name} "
                                 f"(first: {lost[0]}); labels are never re-rolled")
        previous = current


def require_published(frame_dir: Path, name: str) -> bytes:
    """The committed blob of `name`, when PUBLISHED_REF holds the same blob (RUBRIC.md item 6)."""
    blob = require_committed(frame_dir, name)
    if _git(frame_dir, "rev-parse", "--verify", "-q", f"{PUBLISHED_REF}^{{commit}}").returncode != 0:
        raise FrameError(f"FIX: {PUBLISHED_REF} is missing; fetch it (reconcile reads only labels merged to main)")
    if committed_blob(frame_dir, name, PUBLISHED_REF) != blob:
        raise FrameError(f"FIX: {name} is not on {PUBLISHED_REF} as committed here; "
                         "merge the labels to main and fetch before reconcile")
    return blob


def _kappa(first: dict, second: dict, ids: list[str], key: str) -> float | str:
    value = cohen_kappa([first[t][key] for t in ids], [second[t][key] for t in ids])
    return KAPPA_UNDEFINED if value is None else round(value, 6)


def _label_error(ids: list[str], recheck: dict, final: dict) -> dict:
    errors = sum(recheck[t]["in_frame"] != final[t] for t in ids)
    if not ids:
        return {"n": 0, "errors": 0, "rate": None, "wilson95": None}
    return {"n": len(ids), "errors": errors, "rate": round(errors / len(ids), 6),
            "wilson95": [round(x, 6) for x in wilson(errors, len(ids))]}


def reconcile(frame_dir: Path) -> dict:
    """Write frame.jsonl from labels on PUBLISHED_REF made under the committed, unchanged rubric."""
    population, src = load_population(frame_dir)
    _, rubric_sha = committed_rubric(frame_dir)
    manifest_name = f"{LABELS_DIR}/{MANIFEST_FILE}"
    manifest = parse_manifest(require_published(frame_dir, manifest_name))
    check_rubric_unchanged(manifest, rubric_sha)
    first_label = commits_touching(frame_dir, LABELS_DIR, "HEAD")[-1]
    if commits_touching(frame_dir, RUBRIC_FILE, f"{first_label}..HEAD"):
        raise FrameError(f"FIX: {RUBRIC_FILE} changed in a commit after the first label ({first_label[:12]}); "
                         "every label is void and labeling starts over")
    label_files: dict[str, dict] = {}

    def committed_labels(labeler: str, optional: bool = False) -> dict[str, dict]:
        name = f"{LABELS_DIR}/{labeler}.jsonl"
        if optional and labeler not in manifest["labels_sha256"] and not (frame_dir / name).exists():
            return {}
        blob = require_published(frame_dir, name)
        sha = hashlib.sha256(blob).hexdigest()
        if manifest["labels_sha256"].get(labeler) != sha or manifest["rubric_sha256"].get(labeler) != rubric_sha:
            raise FrameError(f"FIX: {name} does not match {manifest_name}; labels enter only through ingest")
        check_append_only(frame_dir, name)
        labels = {row["task_id"]: row for row in rows_from_blob(blob)}
        label_files[labeler] = {"sha256": sha, "labels": len(labels)}
        return labels

    ids = [row["task_id"] for row in population]
    first, second = (committed_labels(labeler) for labeler in FIRST_PASS)
    for labeler, labels in zip(FIRST_PASS, (first, second)):
        missing = [t for t in ids if t not in labels]
        if missing:
            raise FrameError(f"FIX: {labeler} has no label for {len(missing)} statements (first: {missing[0]}); ingest them first")
    by_id = {row["task_id"]: row for row in population}
    labeled = [t for t in ids if not is_refusal(first[t]) and not is_refusal(second[t])]
    kappa = {k: _kappa(first, second, labeled, k) for k in ("in_frame", "a", "b", "c")}
    split = disagreements(first, second)
    in_split = set(split)
    write_jsonl(frame_dir / DISAGREEMENTS_FILE, [
        {**{k: by_id[t][k] for k in ("task_id", "soc", "task")}, FIRST_PASS[0]: first[t], FIRST_PASS[1]: second[t]}
        for t in split
    ])
    adjudicated = committed_labels("adjudicator", optional=True)
    missing = [t for t in split if t not in adjudicated]
    if missing:
        raise FrameError(f"FIX: {len(missing)} of {len(split)} disagreements lack an adjudicator label; "
                         "run `p90 frame prompts --labeler adjudicator`, label them, then ingest")
    stray = sorted((t for t in adjudicated if t not in in_split), key=int)
    if stray:
        raise FrameError(f"FIX: the adjudicator labeled {len(stray)} statements the first pass agrees on "
                         f"(first: {stray[0]}); an adjudicator label applies only to a disagreement")
    final = {}
    for t in ids:
        row = adjudicated[t] if t in in_split else first[t]
        final[t] = not is_refusal(row) and row["in_frame"]  # an adjudicator refusal record is out of the frame
    recheck = committed_labels("recheck", optional=True)
    wanted = recheck_ids(population, src["sha256"])
    if any(t not in recheck for t in wanted):
        raise FrameError(f"FIX: the recheck has {len(recheck)} of {len(wanted)} labels; ingest the rest first")
    refusals = {name: sum(map(is_refusal, rows.values())) for name, rows in
                ((FIRST_PASS[0], first), (FIRST_PASS[1], second), ("adjudicator", adjudicated), ("recheck", recheck))}
    # Label error leaves out a statement whose recheck or adjudicator row is a refusal record.
    wanted = [t for t in wanted if not is_refusal(recheck[t]) and not (t in in_split and is_refusal(adjudicated[t]))]
    one_refused = [t for t in split if is_refusal(first[t]) or is_refusal(second[t])]
    frame_rows = [by_id[t] for t in ids if final[t]]
    write_jsonl(frame_dir / FRAME_FILE, frame_rows)
    meta = {
        "source": {k: src[k] for k in ("version", "url", "sha256", "statements")},
        "rubric_sha256": rubric_sha,
        "label_files": dict(sorted(label_files.items())),
        "labelers": LABELERS,
        "kappa": kappa,
        "kappa_n": len(labeled),
        "refusals": refusals,
        "first_pass": {"both_in": sum(final[t] for t in ids if t not in in_split),
                       "both_out": sum(not final[t] for t in ids if t not in in_split),
                       "disagree": len(split) - len(one_refused), "refused": len(one_refused)},
        "adjudicated": {"in": sum(final[t] for t in split), "out": sum(not final[t] for t in split)},
        "label_error": {
            **_label_error(wanted, recheck, final),
            "agreed": _label_error([t for t in wanted if t not in in_split], recheck, final),
            "adjudicated": _label_error([t for t in wanted if t in in_split], recheck, final),
        },
        "frame": {"file": FRAME_FILE, "sha256": sha256_file(frame_dir / FRAME_FILE), "tasks": len(frame_rows), "per_group": _counts(frame_rows)},
        "population_per_group": _counts(population),
    }
    write_json(frame_dir / FRAME_META_FILE, meta)
    return meta


def _frame_dir(args: argparse.Namespace) -> Path:
    return Path(args.frame_dir) if args.frame_dir else default_frame_dir()


def _cmd_fetch(args: argparse.Namespace) -> int:
    path, how = fetch(_frame_dir(args))
    print(f"{how} {path} sha256={sha256_file(path)}")
    return 0


def _cmd_prompts(args: argparse.Namespace) -> int:
    frame_dir = _frame_dir(args)
    rows = build_prompts(frame_dir, args.labeler)
    out = Path(args.out) if args.out else repo_root() / "runs" / "frame" / f"{args.labeler}.prompts.jsonl"
    write_jsonl(out, rows)
    model = LABELERS[args.labeler]
    sampling = "no temperature, thinking off" if model.startswith("claude-") else "temperature 0"
    print(f"wrote {len(rows)} {args.labeler} requests ({model}, {sampling}) to {out}")
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    added, present, fixes = ingest(_frame_dir(args), args.labeler, Path(args.results))
    for line in fixes:
        print(line, file=sys.stderr)
    print(f"{args.labeler}: {added} added, {present} already present, {len(fixes)} rejected")
    return 1 if fixes else 0


def _cmd_reconcile(args: argparse.Namespace) -> int:
    frame_dir = _frame_dir(args)
    meta = reconcile(frame_dir)
    kappa = meta["kappa"]["in_frame"]
    shown = kappa if isinstance(kappa, str) else f"{kappa:.4f}"
    adjudicated = meta["first_pass"]["disagree"] + meta["first_pass"]["refused"]
    print(f"kappa in_frame={shown} over {meta['kappa_n']} statements; {adjudicated} statements adjudicated")
    for label, err in (("all", meta["label_error"]), ("agreed", meta["label_error"]["agreed"]),
                       ("adjudicated", meta["label_error"]["adjudicated"])):
        interval = "no interval" if err["wilson95"] is None else f"95% Wilson [{err['wilson95'][0]:.4f}, {err['wilson95'][1]:.4f}]"
        print(f"label error ({label}) {err['errors']}/{err['n']} {interval}")
    print(f"frame: {meta['frame']['tasks']} of {meta['source']['statements']} statements, sha256={meta['frame']['sha256']}")
    return 0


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
    print(f"beacon: drand round {meta['beacon']['round']} ({meta['beacon']['round_time']}), "
          f"lock commit {meta['lock_commit']} merged at {meta['beacon']['merged_at']}")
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

    add("fetch", _cmd_fetch, "Download the pinned O*NET task statements and verify their SHA-256")
    p_p = add("prompts", _cmd_prompts, "Write one labeling request per statement as JSONL (no network)")
    p_p.add_argument("--labeler", required=True, choices=sorted(LABELERS))
    p_p.add_argument("--out", default=None, help="Output JSONL (default: runs/frame/<labeler>.prompts.jsonl)")
    p_i = add("ingest", _cmd_ingest, "Validate and store one labeler's labels; FIX: lines for rejected rows")
    p_i.add_argument("--labeler", required=True, choices=sorted(LABELERS))
    p_i.add_argument("results", help="JSONL, one label object per line")
    from p90 import frame_label  # here, not at the top: it imports this module

    frame_label.register(add)
    add("reconcile", _cmd_reconcile, "Kappa, disagreements, adjudication and label error; writes frame.jsonl")
    p_w = add("wilson", _cmd_wilson, "Print the 95%% Wilson interval for k of n")
    p_w.add_argument("--k", type=int, required=True)
    p_w.add_argument("--n", type=int, required=True)
    add("freeze", _cmd_freeze, "Pin frame.jsonl's hashes and commit in frame.lock (once)")
    p_d = add("draw", _cmd_draw, "Draw the stratified sample seeded by the lock commit and a drand round after its merge")
    p_d.add_argument("--n", type=int, default=SAMPLE_SIZE, help=f"Sample size; the real frame accepts only {SAMPLE_SIZE}")
