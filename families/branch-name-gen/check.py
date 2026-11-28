"""Deterministic checker for branch-name-gen (promoted from f2f04a7b registry row; git-check-ref-format)."""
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
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["ticket_id", "issue_title", "branch_type"]

ALLOWED_TYPES = {"feat", "fix", "chore", "docs", "refactor", "test", "hotfix"}
MAX_LEN = 63
_SLUG_RE = re.compile(r"^(feat|fix|chore|docs|refactor|test|hotfix)/[a-z0-9]+(?:-[a-z0-9]+)*$")


def compute_branch_name(ticket_id: str, issue_title: str, branch_type: str) -> str:
    btype = branch_type.strip().lower()
    tid = re.sub(r"[^a-z0-9]+", "-", ticket_id.strip().lower()).strip("-")
    slug = re.sub(r"[^a-z0-9]+", "-", issue_title.strip().lower()).strip("-")
    prefix = f"{btype}/{tid}-"
    avail = MAX_LEN - len(prefix)
    if len(slug) > avail:
        slug = slug[:avail].rstrip("-")
    return f"{prefix}{slug}"


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs

    fixes: list[str] = []
    if len(raw) > MAX_LEN:
        fixes.append(f"FIX: Branch name exceeds {MAX_LEN} characters (got {len(raw)}).")
    if ".." in raw or "@{" in raw or raw.endswith(".lock") or "//" in raw or raw.startswith("/") or raw.endswith("/"):
        fixes.append("FIX: Branch name violates git-check-ref-format(1) rules.")
    if not _SLUG_RE.fullmatch(raw):
        fixes.append("FIX: Branch name must match '<type>/<lowercase-kebab-slug>' with type in feat|fix|chore|docs|refactor|test|hotfix.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    if output.strip() != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {output.strip()!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)

if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
