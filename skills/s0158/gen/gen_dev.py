import argparse
import hashlib
import json
import sys

DEPOTS = ["Quillon Depot", "Varden Depot", "Mossgate Depot", "Telford Yard", "Ashby Hub"]
CARRIERS = ["Harbor Supply Co", "Northline Freight", "Brightway Carriers", "Ostrel Logistics", "Cedar Lane Transport", "Vantor Haulage"]
STATUS_CUES = {
    "received": ["received", "delivered", "signed for"],
    "in_transit": ["in transit", "en route", "pending"],
    "lost": ["lost", "not located", "claim filed"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def date_str(day_offset):
    # base 2025-01-01 plus offset days, computed without datetime arithmetic pitfalls
    import datetime
    d = datetime.date(2025, 1, 1) + datetime.timedelta(days=day_offset)
    return d.isoformat()


def make_case(seed, n):
    depot = pick(DEPOTS, seed, n, "depot")
    policy_days = 3 + h(seed, n, "pd") % 8  # 3..10
    count = 3 + h(seed, n, "cnt") % 4  # 3..6 records
    layout = h(seed, n, "layout") % 3
    records = []
    for i in range(count):
        sid = f"SH-{40000 + (h(seed, n, f'sid{i}') % 9000)}"
        carrier = pick(CARRIERS, seed, n, f"c{i}")
        dispatch_off = h(seed, n, f"disp{i}") % 60
        status = pick(["received", "in_transit", "lost"], seed, n, f"st{i}")
        if status == "received":
            gap = h(seed, n, f"gap{i}") % (policy_days + 6)
            receipt = date_str(dispatch_off + gap)
        else:
            receipt = "none"
        weight_int = 20 + h(seed, n, f"w{i}") % 2000
        weight_frac = h(seed, n, f"wf{i}") % 10
        weight = f"{weight_int}.{weight_frac}"
        cue = pick(STATUS_CUES[status], seed, n, f"cue{i}")
        records.append({
            "shipment_id": sid,
            "carrier": carrier,
            "dispatch_date": date_str(dispatch_off),
            "receipt_date": receipt,
            "status": status,
            "weight_kg": float(weight),
            "_weight_text": weight,
            "_cue": cue,
        })

    lines = []
    if layout == 0:
        lines.append(f"{depot} shipment register. Corporate retention limit: {policy_days} days from dispatch to receipt.")
        lines.append("Shipment | Carrier | Dispatched | Received | Weight (kg) | Remarks")
        for r in records:
            lines.append(f"{r['shipment_id']} | {r['carrier']} | {r['dispatch_date']} | {r['receipt_date']} | {r['_weight_text']} | {r['_cue']}")
    elif layout == 1:
        lines.append(f"Maintenance packet for {depot}. Policy: a dispatched shipment must be received within {policy_days} days.")
        for r in records:
            lines.append(f"Shipment {r['shipment_id']} was sent by {r['carrier']} on {r['dispatch_date']}; receipt date {r['receipt_date']}. Weight {r['_weight_text']} kg. Status: {r['_cue']}.")
    else:
        lines.append(f"Packet of logistics records, {depot}.")
        lines.append(f"Policy window: {policy_days} days.")
        for r in records:
            lines.append(f"Entry: {r['shipment_id']} / carrier {r['carrier']} / dispatch {r['dispatch_date']} / received {r['receipt_date']} / qty weight {r['_weight_text']}kg / {r['_cue']}")
    text = "\n".join(lines)

    clean_records = []
    for r in records:
        clean_records.append({k: v for k, v in r.items() if not k.startswith("_")})
    facts = {"depot": depot, "policy_days": policy_days, "records": clean_records}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        text, facts = make_case(seed, n)
        row = {
            "id": f"d-s{seed}-t158-{n:02d}",
            "sample_no": 158,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
