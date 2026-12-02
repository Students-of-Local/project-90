from __future__ import annotations


def _r2(x: float) -> float:
    return round(x + 0.0, 2)


def answer(facts: dict) -> dict:
    lines_out = []
    total_duty = 0.0
    total_tariff = 0.0
    total_owed = 0.0
    for ln in facts["lines"]:
        v = float(ln["declared_value"])
        duty = _r2(v * float(ln["duty_rate_pct"]) / 100.0)
        tariff = _r2(v * float(ln["tariff_rate_pct"]) / 100.0)
        line_total = _r2(duty + tariff)
        lines_out.append({
            "description": ln["description"],
            "duty_amount": duty,
            "tariff_amount": tariff,
            "line_total": line_total,
        })
        total_duty += duty
        total_tariff += tariff
        total_owed += line_total
    return {
        "lines": lines_out,
        "total_duty": _r2(total_duty),
        "total_tariff": _r2(total_tariff),
        "total_owed": _r2(total_owed),
    }
