from __future__ import annotations


def answer(facts):
    lines = []
    total = 0.0
    for c in facts["charges"]:
        tax = c["base_amount"] * c["tax_rate_percent"] / 100.0
        due = round(c["base_amount"] + tax - c["prepaid_amount"], 2)
        lines.append({"charge_type": c["charge_type"], "amount_due": due})
        total += due
    return {
        "shipment_ref": facts["shipment_ref"],
        "payee": facts["payee"],
        "total_payable": round(total, 2),
        "payment_method": facts["payment_method"],
        "lines": lines,
    }
