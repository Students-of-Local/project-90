from __future__ import annotations


def _r2(x: float) -> float:
    return round(x + 0.0, 2)


def answer(facts: dict) -> dict:
    lines_out = []
    total = 0.0
    for ln in facts["lines"]:
        value = float(ln["value"])
        base = _r2(value * float(ln["base_duty_rate"]) / 100.0)
        add = _r2(value * float(ln["additional_tariff_rate"]) / 100.0)
        line_total = _r2(base + add)
        total += line_total
        lines_out.append({
            "line_no": int(ln["line_no"]),
            "base_duty": base,
            "additional_duty": add,
            "line_total": line_total,
        })
    return {
        "shipment_ref": facts["shipment_ref"],
        "currency": facts["currency"],
        "lines": lines_out,
        "total_duty": _r2(total),
    }
