from __future__ import annotations


def answer(facts: dict) -> dict:
    vendors = []
    for v in facts["vendors"]:
        order_total = v["order_total"]
        invoiced_total = v["invoiced_total"]
        vendors.append({
            "vendor": v["name"],
            "order_total": order_total,
            "invoiced_total": invoiced_total,
            "balance_owed": invoiced_total - order_total,
        })
    c = facts["client"]
    return {
        "vendor_balances": vendors,
        "client_balance": {
            "client": c["name"],
            "charges": c["charges"],
            "payments": c["payments"],
            "outstanding": c["charges"] - c["payments"],
        },
    }
