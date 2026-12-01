import argparse
import hashlib
import json
import sys

RECORD_PREFIXES = ["REC", "LOG", "RL", "WH"]
SHIP_PREFIXES = ["SHP", "BOL", "ASN"]
STATUSES = {
    "received": ["received", "arrived at dock"],
    "stored": ["stored", "put away"],
    "dispatched": ["dispatched", "left depot"],
    "delivered": ["delivered", "handed over"],
}
NOTES = [
    "Pallets placed in bay {b}",
    "Cartons checked against manifest",
    "Partial load, balance to follow",
    "Damaged seal noted at intake",
    "Signed by night shift lead",
    "Re-palletized before transfer",
    "Route via cross-dock {b}",
]
BAYS = ["C2", "D7", "A11", "F4", "B9"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n, idx):
    pick = lambda salt, k: h(seed, n * 100 + idx, salt) % k
    rec_pre = RECORD_PREFIXES[pick("rp", len(RECORD_PREFIXES))]
    ship_pre = SHIP_PREFIXES[pick("sp", len(SHIP_PREFIXES))]
    record_id = f"{rec_pre}-{1000 + pick('rn', 8999)}"
    shipment_ref = f"{ship_pre}-{10000 + pick('sn', 89999)}"
    month = 1 + pick("mo", 12)
    day = 1 + pick("dy", 28)
    year = 2025 + pick("yr", 2)
    event_date = f"{year:04d}-{month:02d}-{day:02d}"
    status_names = list(STATUSES.keys())
    status = status_names[pick("st", len(status_names))]
    cue_list = STATUSES[status]
    cue = cue_list[pick("cue", len(cue_list))]
    quantity = 1 + pick("qty", 480)
    note_t = NOTES[pick("note", len(NOTES))]
    bay = BAYS[pick("bay", len(BAYS))]
    notes = note_t.format(b=bay)
    style = pick("style", 3)
    if style == 0:
        text = (f"Log {record_id} for shipment {shipment_ref} on {event_date}: "
                f"{cue}, quantity {quantity}. Note: {notes}.")
    elif style == 1:
        text = (f"{record_id} | {shipment_ref} | {event_date} | {cue} | "
                f"qty {quantity} | {notes}")
    else:
        text = (f"On {event_date} shipment {shipment_ref} ({record_id}) was {cue}; "
                f"units handled: {quantity}. {notes}")
    facts = {
        "record_id": record_id,
        "shipment_ref": shipment_ref,
        "event_date": event_date,
        "status": status,
        "quantity": quantity,
        "notes": notes,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 158
    for idx in range(args.per_task):
        text, facts = make_row(args.seed, sample_no, idx)
        row = {
            "id": f"d-s{args.seed}-t{sample_no}-{idx:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
