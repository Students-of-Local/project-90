"""Pure-code op markdown_toc_gen (markdown-toc-gen)."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from typing import Any
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from families._common import make_sendback_expected, missing_required_inputs
REQUIRED_INPUTS = ["markdown", "max_depth"]
def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    md = str(case_input["markdown"])
    max_depth = int(case_input["max_depth"])
    in_fence = False
    seen: dict[str, int] = {}
    items = []
    for ln in md.splitlines():
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", ln)
        if m:
            lvl = len(m.group(1))
            txt = m.group(2).strip()
            base = re.sub(r"[^\w\s-]", "", re.sub(r"[`*_~]", "", txt.lower())).replace(" ", "-")
            n = seen.get(base, 0)
            seen[base] = n + 1
            sl = base if n == 0 else f"{base}-{n}"
            if lvl <= max_depth:
                items.append((lvl, txt, sl))
    if not items:
        return ""
    min_l = min(l for l, _, _ in items)
    return "\n".join(f"{'  ' * (l - min_l)}- [{t}](#{s})" for l, t, s in items)
