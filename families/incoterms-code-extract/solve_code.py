"""Pure-code baseline solver for incoterms-code-extract.

Handles explicit 3-letter code + structured 'Delivery point:' / 'Named location:' clauses;
natural-language PO prose with spelled-out terms and embedded named places shows model value.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["po_text", "place_clause"]
CODES_RE = re.compile(r"\b(EXW|FCA|CPT|CIP|DAP|DPU|DDP|FAS|FOB|CFR|CIF)\b")


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    po_text = str(case_input["po_text"])
    p_clause = str(case_input["place_clause"]).strip()

    m_code = CODES_RE.search(po_text)
    if not m_code:
        return "{}"
    code = m_code.group(1)

    m_place = re.match(r"^(?:Delivery point|Named location|Named point):\s*(.+?)\.?$", p_clause)
    if not m_place:
        return "{}"
    place = m_place.group(1).strip()

    return json.dumps({"rule": code, "place": place, "version": "Incoterms 2020"}, ensure_ascii=False, sort_keys=True)
