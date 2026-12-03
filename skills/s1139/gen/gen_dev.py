import argparse
import hashlib
import json

TITLES = [
    "Harbor Notes Quarterly", "Ridge Field Almanac", "Copper Lantern Review",
    "Millbrook County Gazette", "Tidewater Garden Monthly", "Summit Trail Bulletin",
    "North Orchard Journal", "Lakeside Youth Report",
]
PRINTERS = [
    "Quillon Press Co", "Harrow & Vale Printing", "Brightline Litho LLC",
    "Stonegate Print Works", "Maple Cross Graphics", "Ironbridge Offset Inc",
    "Ember Hill Printers", "Crestview Color Co",
]
METHODS = [
    ("electronic transmission", ["transmitted", "uploaded", "sent electronically"]),
    ("hand delivery", ["delivered by hand", "courier", "hand delivered"]),
    ("mail", ["mailed", "sent by mail", "postal"]),
]
CONFIRM = [
    ("yes", ["receipt confirmed", "confirmed received"]),
    ("no", ["no confirmation", "pending receipt"]),
]


def rnd(seed, n, k):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(h, 16)


def make_row(seed, n, idx):
    title = TITLES[rnd(seed, n, "t") % len(TITLES)]
    printer = PRINTERS[rnd(seed, n, "p") % len(PRINTERS)]
    mi = rnd(seed, n, "m") % len(METHODS)
    method, mcues = METHODS[mi]
    ci = rnd(seed, n, "c") % len(CONFIRM)
    confirmed, ccues = CONFIRM[ci]
    month = 1 + rnd(seed, n, "mo") % 12
    day = 1 + rnd(seed, n, "d") % 28
    year = 2025 + rnd(seed, n, "y") % 2
    date = f"{year:04d}-{month:02d}-{day:02d}"
    mcue = mcues[rnd(seed, n, "mc") % len(mcues)]
    ccue = ccues[rnd(seed, n, "cc") % len(ccues)]
    layout = idx % 3
    if layout == 0:
        text = (f"Log entry {n}: Publication master {title} Master was {mcue} to {printer} "
                f"on {date}. Status: {ccue}.")
    elif layout == 1:
        text = (f"| Job | Title | Vendor | Sent | Status |\n"
                f"| J-{n:04d} | {title} Master | {printer} | {date} | {mcue}; {ccue} |")
    else:
        text = (f"Packet item {n}. Shipping record for {title} Master. Recipient: {printer}. "
                f"Dated {date}. The file was {mcue}, and {ccue}.")
    facts = {
        "master_title": title,
        "printer_name": printer,
        "method": method,
        "date_sent": date,
        "confirmed": confirmed,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 1139
    for i in range(a.per_task):
        n = a.seed * 1000 + i
        text, facts = make_row(a.seed, i, i)
        row = {
            "id": f"d-s{a.seed}-t{sample_no}-{i:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
