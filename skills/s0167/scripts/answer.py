from __future__ import annotations


def answer(facts):
    rnd = lambda x: round(x + 0.0, 2)
    lines = []
    total = 0.0
    for ln in facts["lines"]:
        cv = ln["customs_value"]
        duty = cv * ln["duty_rate"] / 100.0
        add = cv * ln["additional_tariff_rate"] / 100.0
        t = duty + add
        total += t
        lines.append({
            "item": ln["item"],
            "duty_amount": rnd(duty),
            "additional_tariff_amount": rnd(add),
            "total_amount": rnd(t),
        })
    return {
        "importer": facts["importer"],
        "currency": facts["entry_currency"],
        "lines": lines,
        "total_duty_and_tariff": rnd(total),
    }
