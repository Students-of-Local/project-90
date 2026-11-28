"""Pure-code op budget_variance (budget-variance)."""
from __future__ import annotations
import json, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from families._common import make_sendback_expected, missing_required_inputs
REQUIRED_INPUTS = ["month", "categories"]
def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    month = str(case_input["month"]).strip()
    items = []
    tp = ta = 0
    for c in case_input["categories"]:
        p, a = int(c["planned_cents"]), int(c["actual_cents"])
        v = a - p
        pct = float((Decimal(v) * Decimal(100) / Decimal(p)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        st = "over" if v > 0 else ("under" if v < 0 else "on_budget")
        items.append({"category": c["category"], "planned_cents": p, "actual_cents": a, "variance_cents": v, "variance_pct": pct, "status": st})
        tp += p; ta += a
    tv = ta - tp
    tpct = float((Decimal(tv) * Decimal(100) / Decimal(tp)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return json.dumps({"month": month, "items": items, "total_planned_cents": tp, "total_actual_cents": ta, "total_variance_cents": tv, "total_variance_pct": tpct}, sort_keys=True)
