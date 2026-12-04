"""Reference answer for family s0221: audit findings report."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _q(d):
    v = float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if v == 0:
        return 0.0
    return v


def answer(facts):
    mat = _d(facts["materiality"])
    triv = _d(facts["trivial_threshold"])
    items = []
    gross = Decimal(0)
    net = Decimal(0)
    exc = 0
    matc = 0
    for it in facts["items"]:
        diff = _d(it["recorded"]) - _d(it["verified"])
        d = abs(diff)
        if diff > 0:
            direction = "overstated"
        elif diff < 0:
            direction = "understated"
        else:
            direction = "none"
        if d == 0:
            finding, action = "no_exception", "none"
        elif d <= triv:
            finding, action = "trivial", "note_only"
        elif d < mat:
            finding, action = "immaterial", "propose_adjustment"
        else:
            finding, action = "material", "escalate_to_partner"
        if finding != "no_exception":
            exc += 1
        if finding == "material":
            matc += 1
        gross += d
        net += diff
        items.append({
            "ref": it["ref"],
            "area": it["area"],
            "finding": finding,
            "direction": direction,
            "difference": _q(d),
            "action": action,
        })
    if gross < mat:
        conclusion = "unmodified"
    elif gross < 3 * mat:
        conclusion = "qualified"
    else:
        conclusion = "adverse"
    return {
        "entity": facts["entity"],
        "period_end": facts["period_end"],
        "items": items,
        "items_tested": len(items),
        "exception_count": exc,
        "material_count": matc,
        "gross_misstatement": _q(gross),
        "net_misstatement": _q(net),
        "conclusion": conclusion,
    }
