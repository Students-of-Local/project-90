"""Reference answer for the rate-metrics family."""
from __future__ import annotations

import datetime
from decimal import Decimal
from fractions import Fraction

PERCENT = ("on_time_delivery_rate", "order_fulfillment_rate", "defect_percentage")


def _fr(x):
    return Fraction(Decimal(str(x)))


def _q(fr):
    """Hundredths, half up (away from zero)."""
    neg = fr < 0
    a = -fr if neg else fr
    q = int((a * 100 + Fraction(1, 2)) // 1)
    return -q if neg else q


def _num(fr):
    q = _q(fr)
    if q % 100 == 0:
        return q // 100
    return q / 100


def _day(s):
    try:
        return datetime.date.fromisoformat(str(s).strip()[:10])
    except ValueError:
        return None


def _on_time(due, done):
    a, b = _day(due), _day(done)
    if a is not None and b is not None:
        return b <= a
    return str(done) <= str(due)


def answer(facts):
    metric = facts["metric"]
    rows = []
    act = []
    for ln in facts["lines"]:
        if ln["status"] == "cancelled":
            out = "skip"
        else:
            act.append(ln)
            if metric == "on_time_delivery_rate":
                out = "ok" if _on_time(ln["date_due"], ln["date_done"]) else "miss"
            elif metric == "order_fulfillment_rate":
                out = "ok" if _fr(ln["amount_2"]) >= _fr(ln["amount_1"]) else "miss"
            else:
                out = "ok"
        rows.append({"ref": ln["ref"], "outcome": out})
    n = len(act)
    oks = sum(1 for r in rows if r["outcome"] == "ok")
    s1 = sum((_fr(l["amount_1"]) for l in act), Fraction(0))
    s2 = sum((_fr(l["amount_2"]) for l in act), Fraction(0))
    if metric in ("on_time_delivery_rate", "order_fulfillment_rate"):
        num, den = Fraction(oks), Fraction(n)
    elif metric == "inventory_turns":
        num = s1
        den = Fraction(_q(s2 / n), 100) if n else Fraction(0)
    elif metric == "defect_percentage":
        num, den = s2, s1
    else:
        num, den = s2, Fraction(n)
    scale = 100 if metric in PERCENT else 1
    res = num / den * scale if den != 0 else Fraction(0)
    return {
        "company": facts["company"],
        "metric": metric,
        "rows": rows,
        "active_rows": n,
        "numerator": _num(num),
        "denominator": _num(den),
        "result": _num(res),
    }
