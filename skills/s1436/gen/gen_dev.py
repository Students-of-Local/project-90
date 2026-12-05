import argparse
import hashlib
import json
import sys

FAMILY = "s1436"
SAMPLE_NO = 1436

SUPPLIERS = [
    "Harbor Supply Co", "Northfield Parts Ltd", "Crescent Metals", "Bayline Components",
    "Ridgeway Fasteners", "Summit Castings", "Lakeshore Plastics", "Pinecrest Trading",
]
ITEMS = [
    "steel hinge", "brass bushing", "nylon gear", "aluminum bracket", "rubber gasket",
    "ceramic insulator", "copper terminal", "plastic clip", "zinc washer", "steel spring",
]
PREFIXES = ["SH-", "SHP-", "RCV-"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n):
    supplier = SUPPLIERS[h(seed, n, "sup") % len(SUPPLIERS)]
    item = ITEMS[h(seed, n, "item") % len(ITEMS)]
    prefix = PREFIXES[h(seed, n, "pre") % len(PREFIXES)]
    shipment_id = f"{prefix}{1000 + h(seed, n, 'id') % 8999}"
    received = 150 + h(seed, n, "rec") % 9000
    rejected = h(seed, n, "rej") % max(2, received // 6)
    usable = received - rejected
    pct = round(usable * 100.0 / received, 1)

    rec_str = f"{received:,}" if (received >= 1000 and h(seed, n, "comma") % 2 == 0) else str(received)
    pct_str = f"{pct:.1f}%"

    layout = h(seed, n, "layout") % 3
    name_first = h(seed, n, "namepos") % 2 == 0
    abbrev = h(seed, n, "abbr") % 2 == 0
    qty_word = "qty" if abbrev else "units"

    if layout == 0:
        lines = [
            f"Receiving register, {'shipment ' + shipment_id}",
            f"Supplier: {supplier}",
            f"Item: {item}",
            f"Ordered/{qty_word} received: {rec_str}",
            f"Inspection rejects: {rejected}",
            f"Usable share reported by QA: {pct_str}",
        ]
        text = "\n".join(lines)
    elif layout == 1:
        if name_first:
            text = (f"{supplier} delivered {rec_str} {item} pieces under shipment {shipment_id}. "
                    f"Inspection rejected {rejected} of them, and QA recorded the usable share at {pct_str}.")
        else:
            text = (f"Under shipment {shipment_id}, the {item} lot from {supplier} arrived with "
                    f"{rec_str} {qty_word} counted. Rejects at inspection came to {rejected}; "
                    f"the usable percent logged was {pct_str}.")
    else:
        text = (f"Packet, document 1 of 2 (delivery note).\nShipment {shipment_id}, supplier {supplier}.\n"
                f"Item {item}, {qty_word} {rec_str}.\n\n"
                f"Document 2 of 2 (inspection sheet).\nRejected units: {rejected}.\n"
                f"Usable percent noted: {pct_str}.")

    facts = {
        "shipment": {
            "shipment_id": shipment_id,
            "supplier": supplier,
            "item_name": item,
            "received_count": received,
            "rejected_count": rejected,
            "usable_percent_rounded": pct,
        }
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
