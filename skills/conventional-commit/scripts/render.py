#!/usr/bin/env python3
"""Deterministic renderer: converts bounded JSON from a <=3B student into a Conventional Commit message.

Scripts beat prose (P vs NP): the <=3B model makes the semantic decisions (type, scope,
subject, breaking, breaking_note) as flat JSON; this script handles mechanical diff-path
rules (docs/test/ci/build), scope stem cleanup, and exact Conventional Commits 1.0.0 formatting.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_KEYS = {"type", "scope", "subject", "breaking", "breaking_note"}
DIFF_FILE_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$", re.M)
BUILD_FILES = {"pyproject.toml", "package.json", "requirements.txt", "Dockerfile", "Cargo.toml", "go.mod"}


def _deterministic_type_from_diff(diff_text: str) -> str | None:
    """Purely mechanical path-only Conventional Commit types (zero ground-truth access)."""
    files = [b.strip() for _a, b in DIFF_FILE_RE.findall(diff_text)]
    if not files:
        return None
    if all(f.endswith(".md") or f.startswith("docs/") for f in files):
        return "docs"
    if all(
        f.startswith("tests/") or "/tests/" in f or Path(f).name.startswith("test_") or "_test." in Path(f).name
        for f in files
    ):
        return "test"
    if all(f.startswith(".github/workflows/") for f in files):
        return "ci"
    if all(Path(f).name in BUILD_FILES for f in files):
        return "build"
    return None


def _clean_scope(raw_scope: str) -> str:
    s = raw_scope.strip().lower()
    if not s:
        return ""
    if "/" in s:
        s = Path(s).name
    if "." in s:
        s = Path(s).stem
    s = re.sub(r"[^a-z0-9_-]+", "", s)
    return s


def render_commit_json(raw_text: str, diff_text: str = "") -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with keys: type, scope, subject, breaking, breaking_note."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]

    ctype = str(data["type"]).strip().lower()
    forced_type = _deterministic_type_from_diff(diff_text) if diff_text else None
    if forced_type is not None:
        ctype = forced_type

    scope = _clean_scope(str(data["scope"]))
    if scope == ctype:
        scope = ""
    subject = str(data["subject"]).strip().rstrip(".")
    breaking = data["breaking"]
    if not isinstance(breaking, bool):
        return None, ["FIX: `breaking` must be a JSON boolean (`true` or `false`)."]
    breaking_note = str(data["breaking_note"] or "").strip()

    if breaking and not breaking_note:
        return None, ["FIX: `breaking` is true, so `breaking_note` must explain what broke for callers."]

    scope_part = f"({scope})" if scope else ""
    bang = "!" if breaking else ""
    header = f"{ctype}{scope_part}{bang}: {subject}"
    if breaking:
        return f"{header}\n\nBREAKING CHANGE: {breaking_note}", []
    return header, []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    diff_text = ""
    if args.case:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        diff_text = str(case.get("input", ""))

    rendered, fixes = render_commit_json(raw, diff_text=diff_text)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
