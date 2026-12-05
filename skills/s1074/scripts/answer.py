"""Reference answer for s1074: monitor in-house stock movement and complete the transfer form."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    cost = {}
    reorder = {}
    for it in facts["items"]:
        cost[it["item_code"]] = Decimal(str(it["unit_cost"]))
        reorder[it["item_code"]] = int(it["reorder_point"])
    cls = {loc["location"]: loc["account_class"] for loc in facts["locations"]}
    bal = {}
    for b in facts["balances"]:
        key = (b["item_code"], b["location"])
        bal[key] = bal.get(key, 0) + int(b["on_hand"])

    lines = []
    total = Decimal("0.00")
    held = 0
    for m in facts["movements"]:
        item = m["item_code"]
        src = m["from_location"]
        dst = m["to_location"]
        qty = int(m["qty"])
        before = bal.get((item, src), 0)
        if qty > before:
            held += 1
            lines.append({
                "move_ref": m["move_ref"],
                "item_code": item,
                "from_location": src,
                "to_location": dst,
                "status": "held_short_stock",
                "qty_posted": 0,
                "source_balance_after": bal.get((item, src), 0),
                "dest_balance_after": bal.get((item, dst), 0),
                "transfer_value": 0.0,
                "debit_account": "none",
                "credit_account": "none",
                "entry_type": "held_no_entry",
                "low_stock_alert": "no",
            })
            continue
        bal[(item, src)] = before - qty
        bal[(item, dst)] = bal.get((item, dst), 0) + qty
        value = _money(cost.get(item, Decimal("0")) * qty)
        total += value
        debit = cls.get(dst, "none")
        credit = cls.get(src, "none")
        entry = "location_change_only" if debit == credit else "journal_entry"
        after_src = bal[(item, src)]
        alert = "yes" if after_src < reorder.get(item, 0) else "no"
        lines.append({
            "move_ref": m["move_ref"],
            "item_code": item,
            "from_location": src,
            "to_location": dst,
            "status": "posted",
            "qty_posted": qty,
            "source_balance_after": after_src,
            "dest_balance_after": bal[(item, dst)],
            "transfer_value": float(value),
            "debit_account": debit,
            "credit_account": credit,
            "entry_type": entry,
            "low_stock_alert": alert,
        })
    return {
        "form_batch": facts["form_batch"],
        "movements": lines,
        "total_posted_value": float(total),
        "held_count": held,
    }
