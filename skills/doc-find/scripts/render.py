#!/usr/bin/env python3
"""Deterministic BM25-lite passage search renderer for the doc-find Project 90 skill.

Takes the search card the model emits on `--input` (root, query, glob, limit,
query_terms) and returns one JSON object with the ranked best passages. The
renderer owns every number: term frequency, inverse document frequency, the
exact-phrase bonus, line numbers, snippets, and tie-breaking. It never reads
`--case`, so it cannot see expected answers.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

STOPWORDS = frozenset(
    """
    a an and are as at be been but by for from had has have i if in into is it its
    me my not of on or our so than that the their them then there these they this
    to up us was we were what when where which who will with you your
    """.split()
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
CARD_KEYS = ("root", "query", "glob", "limit", "query_terms")
PHRASE_BONUS = 2.0
MAX_LIMIT = 50


def content_terms(text: str) -> list[str]:
    """Lowercase word tokens, punctuation-free, minus stopwords and 1-char noise."""
    out: list[str] = []
    for tok in TOKEN_RE.findall(text.lower()):
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        out.append(tok)
    return out


def normalize_terms(raw: list[object]) -> list[str]:
    """Flatten, clean, and de-duplicate card terms while preserving first order."""
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        for tok in content_terms(item):
            if tok not in seen:
                seen.add(tok)
                out.append(tok)
    return out


def glob_to_regex(pattern: str) -> str:
    """Translate a `/`-separated glob (with `**`) into an anchored regex."""
    out: list[str] = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "*":
            if pattern[i : i + 3] == "**/":
                out.append("(?:[^/]+/)*")
                i += 3
            elif pattern[i : i + 2] == "**":
                out.append(".*")
                i += 2
            else:
                out.append("[^/]*")
                i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        elif ch == "[":
            close = pattern.find("]", i + 1)
            if close == -1:
                out.append(r"\[")
                i += 1
            else:
                body = pattern[i + 1 : close]
                if body.startswith("!"):
                    body = "^" + body[1:]
                out.append("[" + body + "]")
                i = close + 1
        else:
            out.append(re.escape(ch))
            i += 1
    return "^" + "".join(out) + "$"


def check_glob(pattern: object) -> list[str]:
    if not isinstance(pattern, str) or not pattern.strip():
        return ["FIX: `glob` must be a non-empty relative pattern such as `*.md`."]
    if pattern.startswith("/") or "\\" in pattern:
        return ["FIX: `glob` must be a relative pattern that uses `/` separators."]
    if any(part == ".." for part in pattern.split("/")):
        return ["FIX: `glob` must not contain a `..` segment; keep it inside root."]
    return []


def resolve_root(raw: object) -> tuple[Path | None, list[str]]:
    if not isinstance(raw, str) or not raw.strip():
        return None, ["FIX: `root` must be a non-empty directory path."]
    path = Path(raw.strip())
    if not path.is_absolute():
        path = Path.cwd() / path
    if path.is_symlink():
        return None, [
            "FIX: `root` must not be a symlink; point at the real corpus directory."
        ]
    if not path.exists() or not path.is_dir():
        return None, [f"FIX: `root` {raw!r} is not an existing directory."]
    return path.resolve(), []


def collect_files(root: Path, pattern: str) -> list[tuple[str, Path]]:
    """Walk root without following symlinks; return matching files sorted by relative path."""
    rx = re.compile(glob_to_regex(pattern))
    found: list[tuple[str, Path]] = []
    stack: list[Path] = [root]
    while stack:
        current = stack.pop()
        for child in sorted(current.iterdir(), key=lambda p: p.name):
            if child.is_symlink():
                continue
            if child.is_dir():
                stack.append(child)
            elif child.is_file():
                rel = child.relative_to(root).as_posix()
                if rx.match(rel):
                    found.append((rel, child))
    found.sort(key=lambda item: item[0])
    return found


def split_lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def render_card(raw: str) -> tuple[str | None, list[str]]:
    text = raw.strip()
    if not text:
        return None, [
            "FIX: Output is empty. Output one JSON object with keys: "
            "root, query, glob, limit, query_terms."
        ]
    if text.startswith("```"):
        lines = text.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    if not (text.startswith("{") and text.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        card = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(card, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = [key for key in CARD_KEYS if key not in card]
    extra = [key for key in card if key not in CARD_KEYS]
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(sorted(extra))}."]
    if not isinstance(card["query"], str) or not card["query"].strip():
        return None, ["FIX: `query` must be the non-empty query string from the input."]
    if not isinstance(card["limit"], int) or isinstance(card["limit"], bool):
        return None, ["FIX: `limit` must be the integer from the input."]
    if not 1 <= card["limit"] <= MAX_LIMIT:
        return None, [f"FIX: `limit` must be between 1 and {MAX_LIMIT}."]
    if not isinstance(card["query_terms"], list):
        return None, ["FIX: `query_terms` must be a JSON array of lowercase words."]

    root, fixes = resolve_root(card["root"])
    if fixes:
        return None, fixes
    fixes = check_glob(card["glob"])
    if fixes:
        return None, fixes

    assert root is not None
    terms = normalize_terms(card["query_terms"])
    if not terms:
        return None, ["FIX: `query_terms` is empty; list the query content words."]

    phrase = " ".join(content_terms(card["query"]))
    files = collect_files(root, card["glob"])

    docs: list[tuple[str, list[str]]] = []
    for rel, path in files:
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        docs.append((rel, split_lines(body)))

    total = len(docs)
    doc_term_sets: list[set[str]] = []
    for _rel, lines in docs:
        seen: set[str] = set()
        for line in lines:
            seen.update(content_terms(line))
        doc_term_sets.append(seen)

    df: dict[str, int] = {term: 0 for term in terms}
    for term_set in doc_term_sets:
        for term in terms:
            if term in term_set:
                df[term] += 1
    idf = {term: math.log(1.0 + total / (1.0 + df[term])) for term in terms}

    # Sum in sorted term order so the score does not depend on the card's term order.
    ordered_terms = sorted(terms)
    scored: list[tuple[float, str, int, str]] = []
    for rel, lines in docs:
        for number, line in enumerate(lines, start=1):
            tokens = content_terms(line)
            if not tokens:
                continue
            counts: dict[str, int] = {}
            for tok in tokens:
                counts[tok] = counts.get(tok, 0) + 1
            score = 0.0
            matched = False
            for term in ordered_terms:
                count = counts.get(term, 0)
                if count:
                    score += (1.0 + math.log(count)) * idf[term]
                    matched = True
            if not matched:
                continue
            if phrase and (" " + phrase + " ") in (" " + " ".join(tokens) + " "):
                score += PHRASE_BONUS
            scored.append((round(score, 6), rel, number, line))

    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    hits = [
        {"file": rel, "line": number, "score": score, "snippet": line}
        for score, rel, number, line in scored[: card["limit"]]
    ]
    result = {"hits": hits, "searched": total, "query_terms": terms}
    return json.dumps(result, ensure_ascii=False, separators=(",", ":")), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
