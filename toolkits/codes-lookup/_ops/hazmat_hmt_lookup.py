"""Pure-code deterministic solver for hazmat-hmt-lookup (49 CFR 172.101 + 172.202)."""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import DATA_DIR, make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["shipping_paper_text", "packing_group_basis"]
_HMT_CACHE: dict[str, list[dict[str, Any]]] | None = None


def _hmt() -> dict[str, list[dict[str, Any]]]:
    global _HMT_CACHE
    if _HMT_CACHE is None:
        rows = json.loads(gzip.decompress((DATA_DIR / "cfr49-172-101-hmt.json.gz").read_bytes()))
        by_un: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            pg = r["packing_group"].strip()
            if pg not in {"", "I", "II", "III"}:
                continue
            by_un.setdefault(r["un"], []).append({
                "un": r["un"],
                "proper_shipping_name": r["proper_shipping_name"],
                "hazard_class": r["hazard_class"],
                "packing_group": pg or None,
            })
        _HMT_CACHE = by_un
    return _HMT_CACHE


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    text = str(case_input["shipping_paper_text"])
    pg_basis = str(case_input["packing_group_basis"]).strip()
    m = re.search(r"\b(UN|NA)\s*(\d{4})\b", text, re.I)
    if not m:
        return "{}"
    un = f"{m.group(1).upper()}{m.group(2)}"
    entries = _hmt().get(un, [])
    if not entries:
        return "{}"

    chosen = entries[0]
    if len(entries) > 1:
        m_pg = re.search(r"\b(III|II|I)\b", pg_basis)
        want_pg = m_pg.group(1) if m_pg else None
        for e in entries:
            if e["packing_group"] == want_pg:
                chosen = e
                break

    parts = [chosen["un"], chosen["proper_shipping_name"], chosen["hazard_class"]]
    if chosen["packing_group"]:
        parts.append(f"PG {chosen['packing_group']}")
    out = {
        "un": chosen["un"],
        "proper_shipping_name": chosen["proper_shipping_name"],
        "hazard_class": chosen["hazard_class"],
        "packing_group": chosen["packing_group"],
        "basic_description": ", ".join(parts),
    }
    return json.dumps(out, ensure_ascii=False, sort_keys=True)
