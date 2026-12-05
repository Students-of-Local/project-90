"""Answer key for s0221: build the audit findings report from the facts."""
from __future__ import annotations

from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def _money(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01")))


def answer(facts):
    mat = _d(facts["materiality"])
    triv = _d(facts["trivial_threshold"])
    findings = []
    net = Decimal(0)
    total_abs = Decimal(0)
    finding_count = 0
    material_count = 0
    for acc in facts["accounts"]:
        diff = _d(acc["book_balance"]) - _d(acc["audited_balance"])
        a = abs(diff)
        if diff > 0:
            direction = "overstated"
        elif diff < 0:
            direction = "understated"
        else:
            direction = "none"
        if a == 0:
            severity, rec = "none", "no_action"
        elif a <= triv:
            severity, rec = "trivial", "log_only"
        elif a < mat:
            severity, rec = "below_materiality", "propose_adjustment"
        else:
            severity, rec = "material", "require_adjustment"
        if diff != 0:
            finding_count += 1
        if severity == "material":
            material_count += 1
        net += diff
        total_abs += a
        findings.append({
            "ref": acc["ref"],
            "account": acc["account"],
            "cause": acc["cause"],
            "difference": _money(diff),
            "direction": direction,
            "severity": severity,
            "recommendation": rec,
        })
    if material_count > 0 or total_abs >= mat:
        conclusion = "adjustment_required"
    elif finding_count > 0:
        conclusion = "exceptions_noted"
    else:
        conclusion = "no_exceptions"
    return {
        "client": facts["client"],
        "period_end": facts["period_end"],
        "findings": findings,
        "finding_count": finding_count,
        "material_count": material_count,
        "net_misstatement": _money(net),
        "total_absolute_misstatement": _money(total_abs),
        "conclusion": conclusion,
    }
