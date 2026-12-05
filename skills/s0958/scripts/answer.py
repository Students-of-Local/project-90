from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

CENT = Decimal("0.01")


def _money(qty: Any, unit: Any) -> Decimal:
    return (Decimal(str(unit)) * Decimal(int(qty))).quantize(CENT, rounding=ROUND_HALF_UP)


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    stock: dict[str, int] = {}
    for it in facts["items"]:
        stock[it["sku"]] = int(it["opening_on_hand"])

    totals = {"purchase": Decimal("0.00"), "sale": Decimal("0.00"), "requisition": Decimal("0.00")}
    voids = 0
    entries = []
    for e in facts["entries"]:
        if e["status"] == "void":
            rtype = "void"
            amount = Decimal("0.00")
            voids += 1
        else:
            rtype = e["doc_kind"]
            amount = _money(e["qty"], e["unit_amount"])
            totals[rtype] += amount
            if e["sku"] in stock:
                qty = int(e["qty"])
                if rtype == "purchase":
                    stock[e["sku"]] += qty
                else:
                    stock[e["sku"]] -= qty
        entries.append(
            {
                "doc_no": e["doc_no"],
                "counterparty": e["counterparty"],
                "record_type": rtype,
                "amount": float(amount),
            }
        )

    closing = []
    for it in facts["items"]:
        on_hand = stock[it["sku"]]
        if on_hand < 0:
            flag = "short"
        elif on_hand <= int(it["reorder_point"]):
            flag = "reorder"
        else:
            flag = "ok"
        closing.append({"sku": it["sku"], "closing_on_hand": on_hand, "stock_flag": flag})

    return {
        "store": facts["store_name"],
        "entries": entries,
        "purchases_total": float(totals["purchase"]),
        "sales_total": float(totals["sale"]),
        "requisitions_total": float(totals["requisition"]),
        "void_count": voids,
        "closing_stock": closing,
    }
