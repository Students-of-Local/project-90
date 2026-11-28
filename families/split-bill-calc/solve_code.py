"""Pure-code baseline solver for split-bill-calc (handles ITEM|/SHARED| lines; narrative prose needs model)."""
from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["receipt_note", "tax_cents", "tip_cents"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    note = str(case_input["receipt_note"]).strip()
    tax = int(case_input["tax_cents"])
    tip = int(case_input["tip_cents"])
    pre: dict[str, Fraction] = {}
    sub = 0
    for ln in note.splitlines():
        parts = ln.strip().split("|")
        if len(parts) == 3 and parts[0] in {"ITEM", "SHARED"}:
            diners = [d.strip() for d in parts[1].split(",") if d.strip()]
            cents = int(parts[2])
            sub += cents
            for d in diners:
                pre[d] = pre.get(d, Fraction(0)) + Fraction(cents, len(diners))
        else:
            return "{}"
    if sub <= 0 or not pre:
        return "{}"
    grand = sub + tax + tip
    exact = {d: pre[d] * Fraction(grand, sub) for d in pre}
    floors = {d: int(v) for d, v in exact.items()}
    rem = grand - sum(floors.values())
    for d in sorted(exact.keys(), key=lambda k: (-(exact[k] - floors[k]), k))[:rem]:
        floors[d] += 1
    return json.dumps(
        {
            "shares": dict(sorted(floors.items())),
            "subtotal_cents": sub,
            "tax_cents": tax,
            "tip_cents": tip,
            "grand_total_cents": grand,
        },
        sort_keys=True,
    )
