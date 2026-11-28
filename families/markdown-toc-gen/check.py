"""Deterministic checker for markdown-toc-gen (promoted from f2f04a7b registry row; GFM heading slugs)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    has_code_fence,
    make_classify,
    parse_abstain,
    parse_sendback,
)

REQUIRED_INPUTS = ["markdown", "max_depth"]

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_TOC_LINE_RE = re.compile(r"^(  )*- \[.+\]\(#[a-z0-9-]+\)$")


def gfm_slug(heading: str, seen: dict[str, int]) -> str:
    """GitHub Flavored Markdown heading anchor slug algorithm."""
    s = heading.strip().lower()
    # Strip markdown inline code/emphasis markers and punctuation except spaces & hyphens
    s = re.sub(r"[`*_~]", "", s)
    s = re.sub(r"[^\w\s-]", "", s)
    s = s.replace(" ", "-")
    base = s
    count = seen.get(base, 0)
    seen[base] = count + 1
    return base if count == 0 else f"{base}-{count}"


def build_toc(markdown: str, max_depth: int) -> str:
    in_fence = False
    seen: dict[str, int] = {}
    items: list[tuple[int, str, str]] = []
    for line in markdown.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _HEADING_RE.match(line)
        if not m:
            continue
        level = len(m.group(1))
        text = m.group(2).strip()
        slug = gfm_slug(text, seen)
        if level <= max_depth:
            items.append((level, text, slug))
    if not items:
        return ""
    min_lvl = min(lvl for lvl, _, _ in items)
    return "\n".join(f"{'  ' * (lvl - min_lvl)}- [{txt}](#{slug})" for lvl, txt, slug in items)


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_abstain(output) is not None or parse_sendback(output) is not None:
        return []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    if has_code_fence(output):
        return ["FIX: Do not wrap TOC output in markdown code fences."]
    lines = output.strip().splitlines()
    for idx, ln in enumerate(lines, start=1):
        if not _TOC_LINE_RE.fullmatch(ln):
            return [f"FIX: Line {idx} must be a nested GFM TOC bullet '  - [Heading](#slug)', got {ln!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    if output.strip() != case["expected"].strip():
        return [f"FAIL: TOC mismatch.\nExpected:\n{case['expected']}\nGot:\n{output.strip()}"]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)

if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
