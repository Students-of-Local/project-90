from __future__ import annotations


def answer(facts: dict) -> dict:
    lines = []
    total = 0
    for ln in facts["license_lines"]:
        lines.append({
            "license_no": ln["license_no"],
            "holder": ln["holder"],
            "fee_amount": ln["fee_amount"],
            "payment_status": ln["payment_status"],
        })
        if ln["payment_status"] == "collected":
            total += ln["fee_amount"]
    return {"total_collected": total, "lines": lines}
