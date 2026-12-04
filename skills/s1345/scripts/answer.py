from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _pct(done: int, total: int) -> float:
    if total <= 0:
        return 0.0
    v = Decimal(done) * Decimal(100) / Decimal(total)
    return float(v.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    wi = facts["work_items"]
    return {
        "project_id": facts["project"]["identifier"],
        "site": facts["site"],
        "report_date": facts["report_date"],
        "percent_complete": _pct(wi["completed"], wi["total"]),
        "completed_items": wi["completed"],
        "open_items": wi["open"],
        "status": facts["status"],
        "next_milestone": facts["next_milestone"],
    }
