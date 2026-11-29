#!/usr/bin/env python3
"""Deterministic renderer: turns extracted ticket JSON into a git-check-ref-format branch slug."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ("type", "ticket_id", "title")
MAX_BRANCH_LEN = 64

TYPE_ALIASES: dict[str, str] = {
    "feat": "feat",
    "feature": "feat",
    "enhancement": "feat",
    "story": "feat",
    "new": "feat",
    "fix": "fix",
    "bug": "fix",
    "bugfix": "fix",
    "defect": "fix",
    "patch": "fix",
    "repair": "fix",
    "hotfix": "hotfix",
    "hot-fix": "hotfix",
    "emergency": "hotfix",
    "urgent": "hotfix",
    "docs": "docs",
    "doc": "docs",
    "documentation": "docs",
    "readme": "docs",
    "guide": "docs",
    "refactor": "refactor",
    "refactoring": "refactor",
    "cleanup": "refactor",
    "clean-up": "refactor",
    "restructure": "refactor",
    "test": "test",
    "tests": "test",
    "testing": "test",
    "qa": "test",
    "spec": "test",
    "chore": "chore",
    "ops": "chore",
    "ci": "chore",
    "build": "chore",
    "deps": "chore",
    "dependency": "chore",
    "maintenance": "chore",
    "infra": "chore",
    "config": "chore",
}

UNICODE_TRANSLIT: dict[str, str] = {
    "ß": "ss",
    "ẞ": "ss",
    "ø": "o",
    "Ø": "o",
    "æ": "ae",
    "Æ": "ae",
    "œ": "oe",
    "Œ": "oe",
    "ł": "l",
    "Ł": "l",
    "đ": "d",
    "Đ": "d",
    "ð": "d",
    "Ð": "d",
    "þ": "th",
    "Þ": "th",
}

QUOTE_PAIRS = (
    ('"', '"'),
    ("'", "'"),
    ("`", "`"),
    ("“", "”"),
    ("‘", "’"),
    ("[", "]"),
    ("(", ")"),
)

LABEL_PREFIX_RE = re.compile(
    r"^(?:title|subject|summary|issue|ticket|feat|feature|fix|bug|bugfix|defect|hotfix|docs|documentation|refactor|test|tests|chore)\s*:\s*",
    re.I,
)


def _strip_outer_wrappers(text: str, strip_brackets: bool = False) -> str:
    s = text.strip()
    changed = True
    while changed and len(s) >= 2:
        changed = False
        for left, right in QUOTE_PAIRS:
            if not strip_brackets and left in ("[", "("):
                continue
            if s.startswith(left) and s.endswith(right):
                s = s[len(left) : len(s) - len(right)].strip()
                changed = True
                break
    return s


def _ascii_fold(text: str) -> str:
    for src, dst in UNICODE_TRANSLIT.items():
        text = text.replace(src, dst)
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"['\u2018\u2019\u02bc\u02bb]", "", folded)


def _normalize_type(raw_type: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw_type, str):
        return None, 'FIX: "type" must be a JSON string.'
    cleaned = _strip_outer_wrappers(raw_type, strip_brackets=True).lower()
    cleaned = re.sub(r"[^a-z-]+", "", cleaned)
    mapped = TYPE_ALIASES.get(cleaned)
    if not mapped:
        return None, (
            f'FIX: Invalid "type" {raw_type!r}. '
            "Choose one of: feat, fix, hotfix, docs, refactor, test, chore."
        )
    return mapped, None


def _normalize_ticket_id(raw_id: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw_id, str):
        return None, 'FIX: "ticket_id" must be a JSON string.'
    cleaned = _strip_outer_wrappers(raw_id, strip_brackets=True)
    cleaned = cleaned.lstrip("#").strip()
    cleaned = re.sub(r"^(?:ticket|issue|id)(?:\s*[:#]\s*|\s+)#?(\d+)$", r"\1", cleaned, flags=re.I)
    folded = _ascii_fold(cleaned).lower()
    kebab = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    if not kebab or not re.search(r"\d", kebab):
        return None, (
            f'FIX: "ticket_id" ({raw_id!r}) must contain a valid ticket ID with digits '
            '(for example "ENG-402" or "319").'
        )
    if len(kebab) > 24:
        return None, f'FIX: "ticket_id" ({kebab!r}) is too long (max 24 chars).'
    return kebab, None


def _clean_title(raw_title: Any, ticket_id: str) -> tuple[str | None, str | None]:
    if not isinstance(raw_title, str):
        return None, 'FIX: "title" must be a JSON string.'
    s = _strip_outer_wrappers(raw_title)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = _strip_outer_wrappers(s)

    while True:
        prev = s
        s = re.sub(r"^\[[^\]]+\]\s*", "", s).strip()
        s = LABEL_PREFIX_RE.sub("", s).strip()
        # Strip accidental duplicate leading ticket ID (e.g., "ENG-402: ..." or "#402: ...")
        tid_pat = r"[-_\s]+".join(re.escape(part) for part in ticket_id.split("-"))
        if ticket_id.isdigit():
            s = re.sub(rf"^#{tid_pat}(?:\s*[:|\-]\s*|\s+)", "", s, flags=re.I).strip()
            s = re.sub(rf"^{tid_pat}\s*[:|\-]\s*", "", s, flags=re.I).strip()
        else:
            s = re.sub(rf"^#?{tid_pat}(?:\s*[:|\-]\s*|\s+)", "", s, flags=re.I).strip()
        s = _strip_outer_wrappers(s)
        if s == prev:
            break

    s = s.rstrip(".!?;:")
    folded = _ascii_fold(s).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    if not slug:
        return None, 'FIX: "title" must produce at least one alphanumeric slug word.'
    return slug, None


def _truncate_slug(slug: str, max_len: int) -> str:
    if len(slug) <= max_len:
        return slug
    parts = [p for p in slug.split("-") if p]
    kept: list[str] = []
    cur_len = 0
    for part in parts:
        added = len(part) if not kept else len(part) + 1
        if cur_len + added <= max_len:
            kept.append(part)
            cur_len += added
        else:
            break
    if not kept:
        return parts[0][:max_len].rstrip("-")
    return "-".join(kept)


def render_branch_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: type, ticket_id, title."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with '{'."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with '{' and ending with '}'."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be a JSON object."]

    expected_set = set(REQUIRED_KEYS)
    missing = [k for k in REQUIRED_KEYS if k not in data]
    extra = sorted(set(data.keys()) - expected_set)
    if missing or extra:
        fixes: list[str] = []
        if missing:
            fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
        if extra:
            fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
        return None, fixes

    fixes: list[str] = []
    branch_type, err = _normalize_type(data["type"])
    if err:
        fixes.append(err)

    ticket_id, err = _normalize_ticket_id(data["ticket_id"])
    if err:
        fixes.append(err)

    if fixes or branch_type is None or ticket_id is None:
        return None, fixes

    slug, err = _clean_title(data["title"], ticket_id)
    if err or slug is None:
        return None, [err or 'FIX: Invalid "title".']

    prefix = f"{branch_type}/{ticket_id}"
    max_slug_len = MAX_BRANCH_LEN - len(prefix) - 1
    if max_slug_len < 2:
        return None, [
            f'FIX: "ticket_id" ({ticket_id!r}) leaves too few characters for the slug under {MAX_BRANCH_LEN} chars.'
        ]

    final_slug = _truncate_slug(slug, max_slug_len)
    if not final_slug:
        return None, ['FIX: "title" must leave at least one valid slug token after truncation.']

    return f"{prefix}-{final_slug}", []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    if args.case:
        _ = json.loads(Path(args.case).read_text(encoding="utf-8"))

    rendered, fixes = render_branch_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
