#!/usr/bin/env python3
"""Deterministic two-layer checker for the conventional-commit Project 90 skill.

Layer 1 (`runtime`): inspects ONLY the raw git diff (case["input"]) and candidate output.
Layer 2 (`grade`):   runs Layer 1 + hidden semantic assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_TYPES = ("feat", "fix", "docs", "refactor", "test", "chore", "perf", "ci", "build", "style", "revert")
HEADER_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[a-z0-9][a-z0-9._/-]*)\))?(?P<bang>!)?:\s(?P<subject>.+)$"
)
DIFF_FILE_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$", re.M)
REMOVED_DEF_RE = re.compile(r"^-\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
ADDED_DEF_RE = re.compile(r"^\+\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
REMOVED_FLAG_RE = re.compile(r"^-[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)
ADDED_FLAG_RE = re.compile(r"^\+[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)

PAST_TENSE_VERBS = {
    "added", "fixed", "updated", "removed", "changed", "refactored", "created",
    "deleted", "implemented", "improved", "moved", "renamed", "replaced",
    "corrected", "resolved", "handled", "cleaned", "documented", "tested",
    "optimized", "bumped", "upgraded", "downgraded", "migrated", "dropped",
}
PREAMBLE_PREFIXES = ("here is", "here's", "sure", "commit message:", "conventional commit:")
BUILD_FILES = {"pyproject.toml", "package.json", "requirements.txt", "Dockerfile", "Cargo.toml", "go.mod"}


def _extract_diff_files(diff_text: str) -> list[str]:
    return [b.strip() for _a, b in DIFF_FILE_RE.findall(diff_text)]


def _detect_removed_public_api(diff_text: str) -> list[str]:
    """Static diff-only check for removed public functions or CLI flags (zero ground-truth leakage)."""
    removed_defs = {m for m in REMOVED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    added_defs = {m for m in ADDED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    dropped_defs = sorted(removed_defs - added_defs)

    removed_flags = set(REMOVED_FLAG_RE.findall(diff_text))
    added_flags = set(ADDED_FLAG_RE.findall(diff_text))
    dropped_flags = sorted(removed_flags - added_flags)
    return dropped_defs + dropped_flags


def _parse_commit(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one Conventional Commit message."]

    if "```" in raw:
        fixes.append("FIX: Remove markdown code fences (```). Output ONLY the plain commit message text.")

    lines = [ln.rstrip() for ln in raw.splitlines()]
    first = lines[0].strip()
    if any(first.lower().startswith(p) for p in PREAMBLE_PREFIXES):
        fixes.append("FIX: Remove conversational preamble. Start immediately with `<type>(<scope>): <subject>`.")

    if first.startswith(('"', "'", "`")) and first.endswith(('"', "'", "`")):
        fixes.append("FIX: Do not wrap the commit message in quotes or backticks.")

    m = HEADER_RE.match(first)
    if not m:
        fixes.append(
            "FIX: First line must match `type(scope): imperative lowercase subject` "
            f"(no spaces before parentheses, valid lowercase type). Got: {first!r}"
        )
        return None, fixes

    ctype = m.group("type")
    scope = m.group("scope") or ""
    bang = bool(m.group("bang"))
    subject = m.group("subject")

    if ctype not in ALLOWED_TYPES:
        fixes.append(f"FIX: Invalid type {ctype!r}. Allowed types: {', '.join(ALLOWED_TYPES)}.")

    if scope and ("." in scope or "/" in scope):
        stem = Path(scope).stem.lower()
        fixes.append(
            f"FIX: Do not include a file extension or path in \"scope\" (got {scope!r}). "
            f"Use a single lowercase word such as {stem!r}."
        )

    if len(first) > 72:
        max_subj = max(20, 72 - (len(first) - len(subject)))
        fixes.append(
            f"FIX: First line is {len(first)} characters (max 72). "
            f"Shorten \"subject\" to at most {max_subj} characters (4-6 short words, drop filler words)."
        )

    if not subject or not subject[0].islower():
        fixes.append(f"FIX: Subject must start with a lowercase imperative verb. Got: {subject!r}")

    if subject.endswith("."):
        fixes.append("FIX: Remove the trailing period `.` at the end of the subject line.")

    first_word = re.split(r"[^a-zA-Z]+", subject.strip())[0].lower()
    if first_word in PAST_TENSE_VERBS:
        fixes.append(
            f"FIX: Subject starts with past-tense verb {first_word!r}. Use imperative mood (e.g., add, fix, remove, update)."
        )

    body_text = "\n".join(lines[1:]).strip()
    has_breaking_footer = bool(re.search(r"^BREAKING[ -]CHANGE:\s*\S+", body_text, re.M))

    if bang and not has_breaking_footer:
        fixes.append(
            "FIX: Header uses `!` for a breaking change, so add a blank line and `BREAKING CHANGE: <details>` footer."
        )
    if has_breaking_footer and not bang:
        fixes.append(
            "FIX: Footer has `BREAKING CHANGE:`, which mismatches the header. Either remove the `BREAKING CHANGE:` footer (if non-breaking) or add `!` before `:` in the header."
        )
    if has_breaking_footer and len(lines) >= 2 and lines[1].strip() != "":
        fixes.append("FIX: Put a blank line between the header and the `BREAKING CHANGE:` footer.")

    parsed = {
        "header": first,
        "type": ctype,
        "scope": scope,
        "breaking": bang or has_breaking_footer,
        "subject": subject,
        "full": raw,
    }
    return parsed, fixes


def check_runtime(diff_text: str, output: str) -> list[str]:
    parsed, fixes = _parse_commit(output)
    if parsed is None:
        return fixes

    files = _extract_diff_files(diff_text)
    is_non_api_only = False
    if files:
        if all(f.endswith(".md") or f.startswith("docs/") for f in files):
            is_non_api_only = True
            if parsed["type"] != "docs":
                fixes.append(
                    f"FIX: Diff only modifies documentation files ({', '.join(files)}). "
                    f"Change \"type\" from {parsed['type']!r} to \"docs\"."
                )
        elif all(
            f.startswith("tests/") or "/tests/" in f or Path(f).name.startswith("test_") or "_test." in Path(f).name
            for f in files
        ):
            is_non_api_only = True
            if parsed["type"] != "test":
                fixes.append(
                    f"FIX: Diff only modifies test files ({', '.join(files)}). "
                    f"Change \"type\" from {parsed['type']!r} to \"test\"."
                )
        elif all(f.startswith(".github/workflows/") for f in files):
            is_non_api_only = True
            if parsed["type"] != "ci":
                fixes.append(
                    f"FIX: Diff only modifies CI workflow files ({', '.join(files)}). "
                    f"Change \"type\" from {parsed['type']!r} to \"ci\" (keep \"scope\" and \"subject\")."
                )
        elif all(Path(f).name in BUILD_FILES for f in files):
            is_non_api_only = True
            if parsed["type"] not in {"build", "chore"}:
                fixes.append(
                    f"FIX: Diff only modifies build/dependency files ({', '.join(files)}). "
                    f"Change \"type\" from {parsed['type']!r} to \"build\" or \"chore\"."
                )

    dropped_api = [] if is_non_api_only else _detect_removed_public_api(diff_text)
    if dropped_api and not parsed["breaking"]:
        fixes.append(
            f"FIX: Diff removes or renames public API/flag ({', '.join(dropped_api)}). "
            "Mark it breaking with `!` before `:` and a blank line followed by `BREAKING CHANGE: ...`."
        )
    if dropped_api and parsed["type"] == "fix":
        fixes.append(
            f"FIX: Removing/renaming public API/flag ({', '.join(dropped_api)}) is a breaking API change (`feat` or `refactor`), not `fix`."
        )
    if not dropped_api and parsed["breaking"]:
        fixes.append(
            "FIX: This diff does NOT remove or rename any public function or CLI flag. "
            "Remove `!` from the header and remove the `BREAKING CHANGE:` footer so it is a single line."
        )

    # Purely syntactic diff hints for cache/perf
    if not is_non_api_only and re.search(r"^\+.*@lru_cache", diff_text, re.M) and parsed["type"] != "perf":
        fixes.append("FIX: Diff adds `@lru_cache` memoization for performance, so type MUST be `perf`.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    parsed, _ = _parse_commit(output)
    if parsed is None:
        return errors

    exp = case["expected"]
    allowed_types = exp.get("allowed_types", [])
    if allowed_types and parsed["type"] not in allowed_types:
        errors.append(f"FAIL: type={parsed['type']!r} not in allowed {allowed_types}")

    allowed_scopes = exp.get("allowed_scopes")
    if allowed_scopes is not None:
        if parsed["scope"] not in allowed_scopes:
            errors.append(f"FAIL: scope={parsed['scope']!r} not in allowed {allowed_scopes}")

    if "breaking" in exp and parsed["breaking"] != bool(exp["breaking"]):
        errors.append(f"FAIL: breaking={parsed['breaking']} expected {bool(exp['breaking'])}")

    keywords = exp.get("required_keywords", [])
    if keywords:
        lower_full = parsed["full"].lower()
        if not any(kw.lower() in lower_full for kw in keywords):
            errors.append(f"FAIL: commit message missing any expected topic keyword from {keywords}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
