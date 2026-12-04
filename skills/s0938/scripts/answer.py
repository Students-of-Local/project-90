"""Answer key for family s0938: ledger, account totals and merchandise reorder."""


def answer(facts):
    balance = 0
    total_charges = 0
    total_payments = 0
    total_credits = 0
    ledger = []
    for entry in facts["entries"]:
        amount = int(entry["amount"])
        kind = entry["entry_type"]
        if kind == "charge":
            balance += amount
            total_charges += amount
        elif kind == "payment":
            balance -= amount
            total_payments += amount
        else:
            balance -= amount
            total_credits += amount
        ledger.append({
            "entry_ref": entry["entry_ref"],
            "entry_type": kind,
            "amount": amount,
            "running_balance": balance,
        })
    if balance > 0:
        status = "balance_due"
    elif balance == 0:
        status = "paid_in_full"
    else:
        status = "overpaid"
    orders = []
    total_order_cost = 0
    for item in facts["inventory"]:
        on_hand = int(item["on_hand"])
        reorder = int(item["reorder_point"])
        par = int(item["par_level"])
        cost = int(item["unit_cost"])
        qty = 0
        if on_hand <= reorder:
            qty = max(0, par - on_hand)
        decision = "order" if qty > 0 else "hold"
        line_cost = qty * cost
        total_order_cost += line_cost
        orders.append({
            "item_name": item["item_name"],
            "decision": decision,
            "order_qty": qty,
            "line_cost": line_cost,
        })
    return {
        "account_holder": facts["account_holder"],
        "ledger": ledger,
        "total_charges": total_charges,
        "total_payments": total_payments,
        "total_credits": total_credits,
        "balance": balance,
        "account_status": status,
        "orders": orders,
        "total_order_cost": total_order_cost,
    }
