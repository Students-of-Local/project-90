import argparse
import hashlib
import json
import sys

FAMILY = "s1074"
SAMPLE_NO = 1074
TASK_ID = "2546"

LOCATIONS = ["Bay North", "Bay South", "Dock East", "Dock West", "Cage Central", "Rack Annex", "Yard Gate", "Mezzanine One"]
ITEMS = [
    ("FX-3381", "Steel hinge", "case"),
    ("PN-1207", "Copper fitting", "box"),
    ("BR-5520", "Brass valve", "each"),
    ("GS-0932", "Gasket ring", "pack"),
    ("PL-7714", "Plywood sheet", "pallet"),
    ("CB-4408", "Cable tie bundle", "bundle"),
    ("SC-2259", "Hex screw", "box"),
    ("AD-6013", "Adhesive tube", "case"),
]
UNITS = ["case", "pallet", "each", "box", "pack", "bundle"]
MONTHS = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12"]


def h(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seq, digest, idx):
    return seq[digest[idx] % len(seq)]


def money(v):
    return f"${v:,.2f}" if v >= 1000 else f"${v:.2f}"


def make_row(seed, n):
    d = h(seed, n)
    src = pick(LOCATIONS, d, 0)
    dst_choices = [x for x in LOCATIONS if x != src]
    dst = pick(dst_choices, d, 1)
    code, name, default_unit = pick(ITEMS, d, 2)
    unit = pick(UNITS, d, 3)
    qty = 20 + (d[4] * 7 + d[5]) % 980
    cents = 50 + (d[6] * 256 + d[7]) % 49950
    unit_value = round(cents / 100.0, 2)
    month = pick(MONTHS, d, 8)
    day = 1 + d[9] % 28
    year = 2026
    date = f"{year}-{month}-{day:02d}"
    tno = f"TR-{2000 + (d[10] * 256 + d[11]) % 7000}"
    total = round(qty * unit_value, 2)

    qty_str = f"{qty:,}" if qty >= 1000 else str(qty)
    style = d[12] % 3
    if style == 0:
        text = (
            f"{name} ({code}) transfer {tno} dated {date}: moved {qty_str} {unit}s "
            f"from {src} to {dst} at {money(unit_value)} per {unit}."
        )
        inp = text
    elif style == 1:
        inp = (
            f"Stock log register\n"
            f"Doc | Date | From | To | Code | Item | Qty | Unit | Unit value\n"
            f"{tno} | {date} | {src} | {dst} | {code} | {name} | {qty_str} | {unit} | {unit_value:.2f}\n"
            f"Note: YTD movements logged for audit; no other transfers this shift."
        )
    else:
        inp = (
            f"Packet: memo on storage moves. Transfer form {tno} is dated {date}. "
            f"Item {code} {name}, quantity {qty} of {unit}, shipped from {src} to {dst}. "
            f"Unit price {money(unit_value)}."
        )

    facts = {
        "transfer": {
            "transfer_no": tno,
            "date": date,
            "from_location": src,
            "to_location": dst,
            "item_code": code,
            "item_name": name,
            "quantity": qty,
            "unit_value": unit_value,
            "unit": unit,
        }
    }
    return inp, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        inp, facts = make_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": inp,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
