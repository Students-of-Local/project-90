import argparse
import hashlib
import json
import sys

PRINTERS = ["Harbor Print Co", "Northgate Litho", "Brightline Graphics", "Cedar Ridge Press", "Summit Offset Ltd", "Lantern Print Works"]
METHODS = [
    ("courier", ["courier", "overnight"]),
    ("mail", ["mailed", "postal"]),
    ("hand_delivery", ["hand delivered", "in person"]),
    ("electronic_transfer", ["ftp", "uploaded", "electronic"]),
]
COMPLETE = [
    ("yes", ["complete", "all files included"]),
    ("no", ["missing", "incomplete"]),
]


def h(seed, n, k=0):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def make_row(seed, n):
    printer = PRINTERS[h(seed, n, 1) % len(PRINTERS)]
    mname, mcues = METHODS[h(seed, n, 2) % len(METHODS)]
    mcue = mcues[h(seed, n, 3) % len(mcues)]
    cname, ccues = COMPLETE[h(seed, n, 4) % len(COMPLETE)]
    ccue = ccues[h(seed, n, 5) % len(ccues)]
    month = 1 + h(seed, n, 6) % 12
    day = 1 + h(seed, n, 7) % 28
    date = f"2026-{month:02d}-{day:02d}"
    pub = f"PM-{100 + h(seed, n, 8) % 900}"
    layout = n % 3
    if layout == 0:
        text = (f"Transmittal log. Printer: {printer}. Publication master {pub} sent on {date} "
                f"by {mcue}. Status of files: {ccue}.")
    elif layout == 1:
        text = (f"| Ref | Printer | Sent | Method | Files |\n"
                f"| {pub} | {printer} | {date} | {mcue} | {ccue} |")
    else:
        text = (f"Packet item 1: dispatch record for {pub}.\n"
                f"Recipient is {printer}; date shipped {date}; route was {mcue}.\n"
                f"Checker note: the master was {ccue} at dispatch.")
    facts = {"printer": printer, "method": mname, "dispatch_date": date, "complete": cname}
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        out = {
            "id": f"d-s{a.seed}-t1139-{n:02d}",
            "sample_no": 1139,
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
