#!/usr/bin/env python3
"""Pure-code heuristic baseline for `conventional-commit` (0 LLM calls).

Uses only general static diff heuristics (no held-out fixture hardcoding) plus
deterministic missing-input detection for the send-back contract.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DIFF_FILE_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$", re.M)
REMOVED_DEF_RE = re.compile(r"^-\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
ADDED_DEF_RE = re.compile(r"^\+\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
REMOVED_FLAG_RE = re.compile(r"^-[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)
ADDED_FLAG_RE = re.compile(r"^\+[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)
BUILD_FILES = {"pyproject.toml", "package.json", "requirements.txt", "Dockerfile", "Cargo.toml", "go.mod"}


def _clean_scope(path_str: str) -> str:
    p = Path(path_str)
    parts = [x for x in p.parts if x not in {"src", "lib", "app", "tests", "docs", ".github", "workflows"}]
    if len(parts) >= 2:
        cand = parts[0]
    else:
        cand = p.stem
    cand = re.sub(r"^test_", "", cand.lower())
    cand = re.sub(r"[^a-z0-9_-]+", "", cand)
    return cand


def _detect_missing_diff(diff_text: str) -> list[str]:
    has_header = bool(DIFF_FILE_RE.search(diff_text)) or (
        bool(re.search(r"^--- .+$", diff_text, re.M)) and bool(re.search(r"^\+\+\+ .+$", diff_text, re.M))
    )
    has_hunk = bool(re.search(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", diff_text, re.M))
    has_change = bool(re.search(r"^[+-](?![+-]{2})", diff_text, re.M))
    if not (diff_text.strip() and has_header and has_hunk and has_change):
        return ["diff"]
    return []


def solve(raw_input: str, *, include_sendback: bool = False) -> str:
    diff_text = str(raw_input)
    if include_sendback:
        missing = _detect_missing_diff(diff_text)
        if missing:
            return json.dumps(
                {
                    "status": "needs_more_data",
                    "missing": missing,
                    "reason": "Input is not a valid unified git diff with at least one hunk.",
                },
                ensure_ascii=False,
            )

    files = [b.strip() for _a, b in DIFF_FILE_RE.findall(diff_text)]
    primary_file = files[0] if files else "module"
    scope = _clean_scope(primary_file)

    removed_defs = {m for m in REMOVED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    added_defs = {m for m in ADDED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    dropped_defs = sorted(removed_defs - added_defs)
    new_defs = sorted(added_defs - removed_defs)

    removed_flags = set(REMOVED_FLAG_RE.findall(diff_text))
    added_flags = set(ADDED_FLAG_RE.findall(diff_text))
    dropped_flags = sorted(removed_flags - added_flags)
    new_flags = sorted(added_flags - removed_flags)

    added_lines = [ln[1:].strip() for ln in diff_text.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    removed_lines = [ln[1:].strip() for ln in diff_text.splitlines() if ln.startswith("-") and not ln.startswith("---")]

    breaking = False
    breaking_note = ""
    ctype = "chore"
    subject = f"update {Path(primary_file).stem}"

    if files and all(f.endswith(".md") or f.startswith("docs/") for f in files):
        ctype = "docs"
        heading = next((ln.lstrip("# ").strip().lower() for ln in added_lines if ln.startswith("#")), "")
        subject = f"document {heading}" if heading else f"update {Path(primary_file).stem} documentation"
    elif files and all(
        f.startswith("tests/") or "/tests/" in f or Path(f).name.startswith("test_") or "_test." in Path(f).name
        for f in files
    ):
        ctype = "test"
        test_fn = next((m for m in re.findall(r"^\+\s*def\s+(test_[a-zA-Z0-9_]+)", diff_text, re.M)), "")
        if test_fn:
            subject = f"add {test_fn.replace('test_', '').replace('_', ' ')} test"
        else:
            subject = f"add tests for {scope or 'module'}"
    elif files and all(f.startswith(".github/workflows/") for f in files):
        ctype = "ci"
        scope = "ci"
        subject = f"update {Path(primary_file).stem} workflow matrix"
    elif files and all(Path(f).name in BUILD_FILES for f in files):
        ctype = "build"
        scope = Path(primary_file).stem.lower()
        dep_match = re.search(r'"([a-zA-Z0-9_-]+)[><=]+([0-9.]+)"', "\n".join(added_lines))
        if dep_match:
            subject = f"bump {dep_match.group(1)} to {dep_match.group(2)}"
        else:
            subject = f"update {scope} configuration"
    elif dropped_defs or dropped_flags:
        ctype = "feat"
        breaking = True
        if dropped_flags:
            old_f = dropped_flags[0]
            new_f = new_flags[0] if new_flags else ""
            subject = f"rename {old_f} flag to {new_f}" if new_f else f"remove {old_f} flag"
            breaking_note = f"CLI flag {old_f} was replaced/removed."
        else:
            subject = f"remove {dropped_defs[0]} function"
            breaking_note = f"{dropped_defs[0]} was removed from public API."
    elif any("@lru_cache" in ln for ln in added_lines):
        ctype = "perf"
        subject = f"cache {Path(primary_file).stem} lookups"
    elif new_defs:
        ctype = "feat"
        subject = f"add {new_defs[0].replace('_', ' ')}"
    elif any(
        tok in "\n".join(added_lines)
        for tok in (".get(", "== 0", "not in", "is None")
    ):
        ctype = "fix"
        subject = f"fix edge case in {Path(primary_file).stem}"
    else:
        ctype = "refactor"
        subject = f"simplify {Path(primary_file).stem} logic"

    if scope == ctype:
        scope = ""
    subject = re.sub(r"\s+", " ", subject).strip().rstrip(".").lower()
    scope_part = f"({scope})" if scope else ""
    bang = "!" if breaking else ""
    prefix = f"{ctype}{scope_part}{bang}: "
    max_subj = 72 - len(prefix)
    if len(subject) > max_subj:
        subject = subject[:max_subj].rstrip()
    header = f"{prefix}{subject}"
    if breaking:
        return f"{header}\n\nBREAKING CHANGE: {breaking_note}"
    return header


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--include-sendback", action="store_true")
    args = ap.parse_args()
    case: dict[str, Any] = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(str(case["input"]), include_sendback=args.include_sendback))
    return 0


if __name__ == "__main__":
    sys.exit(main())
