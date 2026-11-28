"""Synthetic generator for branch-name-gen (promoted from f2f04a7b registry/tasks.json row)."""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "branch-name-gen"
STANDARD_REF = "git-check-ref-format(1) + kebab-case <= 63 chars"
SOURCE_URL = "https://git-scm.com/docs/git-check-ref-format"
SOURCE_VERSION = "Git 2.47+ check-ref-format"
LICENSE_STR = "MIT (synthetic ticket generator; promoted from f2f04a7b registry row)"

TYPES = ["feat", "fix", "chore", "docs", "refactor", "test", "hotfix"]
PUB_PROJECTS = ["ENG", "WEB", "API", "CLI", "OPS"]
SEAL_PROJECTS = ["PLAT", "CORE", "DATA", "SEC", "INFRA"]

PUB_VERBS = ["Fix", "Add", "Update", "Remove", "Optimize", "Validate", "Migrate", "Harden"]
PUB_OBJECTS = ["OAuth2 callback redirect", "CSV export quoting", "webhook retry backoff", "SQLite WAL checkpoint", "TLS cert chain loader", "rate limiter bucket", "pagination cursor token", "JSON Schema validator", "cookie SameSite flag", "gRPC deadline parser"]
PUB_TAILS = ["on Safari 18", "for UTF-8 headers", "under high concurrency", "in CI runner", "with empty payload", "when timezone is UTC"]

SEAL_VERBS = ["Repair", "Implement", "Refactor", "Simplify", "Enforce", "Standardize", "Stabilize", "Audit"]
SEAL_OBJECTS = ["SAML assertion decoder", "Parquet partition writer", "Kafka offset committer", "Redis sentinel failover", "JWT clock skew check", "TLS ALPN negotiation", "gRPC metadata sanitizer", "cron DST transition", "S3 multipart uploader", "DNS SRV resolver"]
SEAL_TAILS = ["for ARM64 hosts", "during cold start", "with strict mode", "on Linux kernels", "after schema bump", "across worker pools"]


def _slug(ticket_id: str, issue_title: str, branch_type: str) -> str:
    btype = branch_type.strip().lower()
    tid = re.sub(r"[^a-z0-9]+", "-", ticket_id.strip().lower()).strip("-")
    body = re.sub(r"[^a-z0-9]+", "-", issue_title.strip().lower()).strip("-")
    prefix = f"{btype}/{tid}-"
    avail = 63 - len(prefix)
    if len(body) > avail:
        body = body[:avail].rstrip("-")
    return f"{prefix}{body}"


def generate_split(split: str, count: int, seed: int, exclude_norm_inputs: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    projs = SEAL_PROJECTS if is_sealed else PUB_PROJECTS
    verbs = SEAL_VERBS if is_sealed else PUB_VERBS
    objs = SEAL_OBJECTS if is_sealed else PUB_OBJECTS
    tails = SEAL_TAILS if is_sealed else PUB_TAILS

    n_inc = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts")
        is_inc = len(rows) < n_inc
        btype = rng.choice(TYPES)
        tid = f"{rng.choice(projs)}-{rng.randint(100, 9999)}"
        punct = rng.choice(["!", "?", " (v2)", ": edge case", ""])
        title = f"{rng.choice(verbs)} {rng.choice(objs)} {rng.choice(tails)}{punct}"
        if is_inc:
            miss = rng.choice([["branch_type"], ["ticket_id"], ["issue_title"]])
            inp: dict[str, Any] = {
                "ticket_id": None if "ticket_id" in miss else tid,
                "issue_title": None if "issue_title" in miss else title,
                "branch_type": None if "branch_type" in miss else btype,
            }
            exp: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"ticket_id": tid, "issue_title": title, "branch_type": btype}
            exp = _slug(tid, title, btype)
            diff = "hard" if len(f"{btype}/{tid.lower()}-{title}") > 63 else "easy"
        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID, split=split, idx=idx, inp=inp, expected=exp,
                incomplete=is_inc, difficulty=diff, standard_ref=STANDARD_REF,
                generator_path=Path(__file__), seed=seed, source_url=SOURCE_URL,
                source_version=SOURCE_VERSION, license_str=LICENSE_STR,
            )
        )
    return rows
