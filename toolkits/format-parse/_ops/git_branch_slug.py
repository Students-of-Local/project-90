"""Pure-code op git_branch_slug (branch-name-gen)."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from typing import Any
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from families._common import make_sendback_expected, missing_required_inputs
REQUIRED_INPUTS = ["ticket_id", "issue_title", "branch_type"]
def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    btype = str(case_input["branch_type"]).strip().lower()
    tid = re.sub(r"[^a-z0-9]+", "-", str(case_input["ticket_id"]).strip().lower()).strip("-")
    slug = re.sub(r"[^a-z0-9]+", "-", str(case_input["issue_title"]).strip().lower()).strip("-")
    prefix = f"{btype}/{tid}-"
    avail = 63 - len(prefix)
    if len(slug) > avail:
        slug = slug[:avail].rstrip("-")
    return f"{prefix}{slug}"
