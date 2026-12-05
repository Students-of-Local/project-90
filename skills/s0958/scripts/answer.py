"""Answer key for s0958: file a daily retail log into purchase, sale and requisition records."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def answer(facts):
    totals = {"purchase": Decimal("0"), "sale": Decimal("0"), "requisition": Decimal("0")}
    net = 0
    entries = []
    for e in facts["entries"]:
        qty = int(e["quantity"])
        amount = (Decimal(qty) * Decimal(str(e["unit_price"]))).quantize(CENT, rounding=ROUND_HALF_UP)
        kind = e["kind"]
        totals[kind] += amount
        net += qty if kind == "purchase" else -qty
        entries.append({"doc_no": e["doc_no"], "kind": kind, "amount": float(amount)})
    return {
        "store": facts["store"],
        "entries": entries,
        "purchases_total": float(totals["purchase"]),
        "sales_total": float(totals["sale"]),
        "requisitions_total": float(totals["requisition"]),
        "net_units": net,
    }
