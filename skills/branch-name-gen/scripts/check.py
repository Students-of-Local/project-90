#!/usr/bin/env python3
"""Deterministic two-layer checker for the branch-name-gen Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output (git-check-ref-format,
length <= 64, standardized <type>/<ticket-id>-<kebab-slug> syntax, zero placeholders, source grounding).
Layer 2 (`grade`):   runs Layer 1 + exact match against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ALLOWED_TYPES = ("feat", "fix", "hotfix", "docs", "refactor", "test", "chore")
MAX_BRANCH_LEN = 64
FORBIDDEN_REF_CHARS = set("~^:?*[\\")
PLACEHOLDER_TOKENS = (
    "placeholder",
    "todo",
    "tbd",
    "xxx",
    "fixme",
    "ticket-id",
    "issue-id",
    "branch-name",
    "slug-here",
    "your-ticket",
    "your-branch",
    "example-slug",
)
UNICODE_TRANSLIT = {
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


def _ascii_fold(text: str) -> str:
    for src, dst in UNICODE_TRANSLIT.items():
        text = text.replace(src, dst)
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"['\u2018\u2019\u02bc\u02bb]", "", folded)


def _extract_input_grounding(input_text: str) -> tuple[set[str], set[str], set[str]]:
    folded = _ascii_fold(input_text).lower()
    words = set(re.findall(r"[a-z0-9]+", folded))
    key_ids = {
        re.sub(r"[^a-z0-9]+", "-", m.group(0).lower()).strip("-")
        for m in re.finditer(r"\b[a-z][a-z0-9]{1,11}[-_]\d{1,6}\b", folded)
    }
    numeric_ids = {
        m.group(1)
        for m in re.finditer(
            r"(?:^|[\s(\[|:,])(?:#|(?:ticket|issue|id)\s*(?:[:#=-]|->)?\s*#?)(\d{1,6})\b",
            folded,
        )
    }
    return words, key_ids, numeric_ids


def _check_git_ref_format(branch: str, fixes: list[str]) -> None:
    if any(ch.isspace() for ch in branch):
        fixes.append("FIX: Git branch names cannot contain spaces or whitespace; use hyphens '-'.")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in branch):
        fixes.append("FIX: Remove ASCII control characters from the git branch name.")
    bad_chars = sorted({ch for ch in branch if ch in FORBIDDEN_REF_CHARS})
    if bad_chars:
        fixes.append(f"FIX: Remove forbidden git ref character(s) ({' '.join(bad_chars)}) from branch name.")
    if ".." in branch:
        fixes.append("FIX: Git branch names cannot contain '..'.")
    if "@{" in branch:
        fixes.append("FIX: Git branch names cannot contain '@{'.")
    if "//" in branch:
        fixes.append("FIX: Git branch names cannot contain '//'.")
    if branch.startswith("/") or branch.endswith("/"):
        fixes.append("FIX: Git branch names cannot start or end with '/'.")
    if branch.endswith("."):
        fixes.append("FIX: Git branch names cannot end with '.'.")
    if branch == "@":
        fixes.append("FIX: Git branch name cannot be '@'.")
    for seg in branch.split("/"):
        if seg.startswith(".") or seg.endswith(".lock"):
            fixes.append("FIX: No git ref component may start with '.' or end with '.lock'.")
            break


def check_runtime(case_input: Any, output: str) -> list[str]:
    input_text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    fixes: list[str] = []
    stripped = output.strip()
    if not stripped:
        return ["FIX: Output is empty. Output one standardized git branch name (<type>/<ticket-id>-<slug>)."]

    if "```" in stripped:
        fixes.append("FIX: Remove markdown code fences. Output ONLY the plain single-line git branch name.")
        return fixes

    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    if len(lines) > 1:
        fixes.append("FIX: Output must be a single line containing ONLY the git branch name.")
        return fixes

    raw = lines[0]
    if raw.startswith("{") and raw.endswith("}"):
        fixes.append("FIX: Output the final git branch string, not raw JSON.")
        return fixes

    if (raw.startswith(('"', "'", "`")) and raw.endswith(('"', "'", "`"))) or raw.startswith(("'", '"', "`")):
        fixes.append("FIX: Remove surrounding quotes or backticks from the branch name.")
        return fixes

    if re.match(r"^(?:git\s+(?:checkout|switch)|branch\s*:)", raw, re.I):
        fixes.append("FIX: Output ONLY the branch name without 'git checkout', 'git switch', or 'branch:' prefixes.")
        return fixes

    _check_git_ref_format(raw, fixes)
    if len(raw) > MAX_BRANCH_LEN or len(raw.encode("utf-8")) > MAX_BRANCH_LEN:
        fixes.append(
            f"FIX: Branch name is {len(raw)} characters (max {MAX_BRANCH_LEN}). "
            f"Shorten the slug at a hyphen word boundary to at most {MAX_BRANCH_LEN} characters."
        )
    if fixes:
        return fixes

    if raw.count("/") != 1:
        fixes.append(
            "FIX: Branch name must use the format '<type>/<ticket-id>-<kebab-slug>' with exactly one '/'."
        )
        return fixes

    btype, rest = raw.split("/", 1)
    if btype not in ALLOWED_TYPES:
        fixes.append(
            f"FIX: Invalid branch type {btype!r}. Use one lowercase type from: {', '.join(ALLOWED_TYPES)}."
        )

    if any("A" <= ch <= "Z" for ch in rest):
        fixes.append("FIX: Branch name must be strictly lowercase kebab-case.")
    if "_" in rest:
        fixes.append("FIX: Replace underscores '_' with hyphens '-' in kebab-case branch names.")
    if "--" in rest or rest.startswith("-") or rest.endswith("-"):
        fixes.append("FIX: Collapse consecutive hyphens '--' and remove leading/trailing hyphens.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", rest):
        fixes.append(
            "FIX: Portion after '<type>/' must be pure lowercase ASCII kebab-case '<ticket-id>-<slug>'."
        )
    if fixes:
        return fixes

    input_words, key_ids, numeric_ids = _extract_input_grounding(input_text)
    folded_input = _ascii_fold(input_text).lower()
    for ph in PLACEHOLDER_TOKENS:
        if ph in rest and ph not in folded_input:
            fixes.append(f"FIX: Remove placeholder token {ph!r} and use the actual ticket fields.")

    parts = rest.split("-")
    slug_parts: list[str] | None = None
    if len(parts) >= 3 and parts[1].isdigit() and f"{parts[0]}-{parts[1]}" in key_ids:
        slug_parts = parts[2:]
    elif len(parts) >= 2 and parts[0].isdigit() and parts[0] in numeric_ids:
        slug_parts = parts[1:]

    if slug_parts is None:
        fixes.append(
            "FIX: Branch must start with an exact ticket ID from the input after '<type>/' "
            "(for example '<type>/eng-402-<slug>' or '<type>/319-<slug>')."
        )
        return fixes

    if not slug_parts:
        fixes.append("FIX: Branch must include at least one kebab-case slug word after the ticket ID.")
        return fixes

    ungrounded = [
        tok
        for idx, tok in enumerate(slug_parts)
        if tok not in input_words
        and not (idx == len(slug_parts) - 1 and len(raw) >= MAX_BRANCH_LEN - 6 and any(w.startswith(tok) for w in input_words))
    ]
    if ungrounded:
        fixes.append(
            f"FIX: Slug word(s) {', '.join(repr(w) for w in ungrounded)} do not appear in the ticket text. "
            "Extract the active issue title verbatim without paraphrasing."
        )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = str(case["expected"]).strip()
    actual = output.strip()
    if actual != expected:
        errors.append(f"FAIL: expected {expected!r}, got {actual!r}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
