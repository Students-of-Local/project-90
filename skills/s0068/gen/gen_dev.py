import argparse
import hashlib
import json
import sys

STORES = [
    "Harbor Supply Co", "Maple Street Market", "Cedar Point Outfitters",
    "Riverside Hardware", "North Ridge Pharmacy", "Lakeview Grocers",
    "Summit Electronics", "Oak Lane Books", "Pine Hollow Feed", "Bayside Apparel",
]
TYPES = ["void", "refund", "discount", "price_override"]
TYPE_CUES = {
    "void": ["VOID", "voided sale"],
    "refund": ["REFUND", "refunded"],
    "discount": ["DISCOUNT", "manual discount"],
    "price_override": ["PRICE OVERRIDE", "price overridden"],
}
APPROVALS = ["manager", "none", "self"]
APP_CUES = {
    "manager": ["approved by manager", "MGR APPROVED"],
    "none": ["NO APPROVAL", "not approved"],
    "self": ["cashier self-approved", "SELF-APPROVED"],
}


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def money(v):
    return f"{v:.2f}"


def build(seed, n, idx):
    store = STORES[h(seed, n, 0) % len(STORES)]
    limits = {
        "void": float(20 + h(seed, n, 1) % 60),
        "refund": float(30 + h(seed, n, 2) % 70),
        "discount": float(15 + h(seed, n, 3) % 40),
        "price_override": float(10 + h(seed, n, 4) % 30),
    }
    tol = float(1 + h(seed, n, 5) % 8)
    esc = float(30 + h(seed, n, 6) % 60)
    n_exc = 2 + h(seed, n, 7) % 4
    n_cash = 2 + h(seed, n, 8) % 3
    exceptions = []
    for i in range(n_exc):
        t = TYPES[h(seed, n, 10 + i) % 4]
        amt = round(limits[t] * (0.5 + (h(seed, n, 30 + i) % 120) / 100.0), 2)
        a = APPROVALS[h(seed, n, 50 + i) % 3]
        exceptions.append({"txn_id": f"T-{seed}{n:02d}{i:02d}", "exception_type": t,
                           "amount": amt, "approval": a})
    cash = []
    for i in range(n_cash):
        exp = round(200 + (h(seed, n, 70 + i) % 90000) / 100.0, 2)
        delta = round(((h(seed, n, 90 + i) % 9000) - 4500) / 100.0, 2)
        cash.append({"drawer_id": f"D-{i+1:02d}", "expected_cash": exp,
                     "counted_cash": round(exp + delta, 2)})
    return {"store_name": store, "limits": limits, "cash_tolerance": tol,
            "escalation_amount": esc, "exceptions": exceptions, "cash": cash}


def render(f, n, idx):
    lines = [f"Loss prevention report - {f['store_name']}"]
    lines.append("Guideline limits (no manager approval needed up to):")
    lines.append(f"  void limit ${money(f['limits']['void'])}; refund limit ${money(f['limits']['refund'])}; "
                 f"discount limit ${money(f['limits']['discount'])}; price override limit ${money(f['limits']['price_override'])}")
    lines.append(f"Cash variance tolerance ${money(f['cash_tolerance'])}; shortage escalation at ${money(f['escalation_amount'])} or more.")
    lines.append("Exception report:")
    for e in f["exceptions"]:
        tcue = TYPE_CUES[e["exception_type"]][idx % 2]
        acue = APP_CUES[e["approval"]][idx % 2]
        lines.append(f"  {e['txn_id']} | {tcue} | amount ${money(e['amount'])} | {acue}")
    lines.append("Drawer count log:")
    for c in f["cash"]:
        lines.append(f"  {c['drawer_id']} expected {money(c['expected_cash'])} counted {money(c['counted_cash'])}")
    lines.append("Please review the exceptions and drawers against the guidelines.")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    for n in range(a.per_task):
        f = build(a.seed, n, n)
        row = {"id": f"d-s{a.seed}-t68-{n:02d}", "sample_no": 68,
               "input": render(f, n, n), "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
