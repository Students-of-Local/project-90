import argparse
import hashlib
import itertools
import json
import datetime
import sys

PUBS = [
    "Harbor Quarterly Review", "Meadowlark Gardening Guide", "The Tidewater Ledger",
    "Northgate Parent Guide", "Copperline Trail Atlas", "Fennimore Alumni Bulletin",
    "Saltmarsh Cookbook Spring Edition", "Lantern Hill Community Notes",
    "Brightwater Annual Report", "Kelp Coast Field Manual", "Windmere Arts Program",
    "Granite Peak Almanac", "Birchwood Library Digest", "Stonebridge Garden Show Catalog",
    "Alder Creek Soccer League Handbook", "Quarry Hill Poetry Journal",
]
P1 = ["Lindqvist", "Aldermere", "Kestrel Bay", "Northfold", "Brackenridge", "Tamsin Hall",
      "Okonkwo", "Varga", "Pellworth", "Halvorsen", "Marlow Gate", "Quillon", "Draycott",
      "Sandvik Row", "Ferrante", "Yarrow Lane"]
P2 = ["Print", "Press", "Graphics", "Lithographers", "Printing", "Offset"]
SUF = ["Co", "Ltd", "Inc", "LLC"]
METHODS = ["courier", "ftp", "email", "mail", "hand_delivery"]
STATUSES = ["received", "pending", "failed"]
CUES = {
    "courier": ["courier", "overnight", "express carrier"],
    "ftp": ["ftp", "sftp", "file transfer"],
    "email": ["email", "e-mail", "attached"],
    "mail": ["mailed", "postal", "usps"],
    "hand_delivery": ["hand delivered", "by hand", "dropped off"],
}
SCUES = {
    "received": ["receipt confirmed", "received by printer", "signed for"],
    "pending": ["awaiting receipt", "no confirmation yet", "awaiting receipt"],
    "failed": ["bounced", "transfer failed", "not received"],
}
SHORT = {
    "courier": "courier", "overnight": "overnight parcel", "express carrier": "express carrier",
    "ftp": "ftp upload", "sftp": "sftp upload", "file transfer": "file transfer to printer server",
    "email": "email", "e-mail": "e-mail", "attached": "message with files attached",
    "mailed": "mailed disc", "postal": "postal parcel", "usps": "usps disc",
    "hand delivered": "hand delivered", "by hand": "by hand", "dropped off": "dropped off at dock",
}
SENT = {
    "courier": "The master left the studio with a courier",
    "overnight": "The master was sent overnight to the printer",
    "express carrier": "An express carrier took the master to the printer",
    "ftp": "The master was uploaded to the printer's ftp server",
    "sftp": "The files were pushed to the printer over sftp",
    "file transfer": "The master went to the printer as a file transfer",
    "email": "The master was sent to the printer by email",
    "e-mail": "The printer got the master by e-mail",
    "attached": "Prepress sent one message to the printer with the files attached",
    "mailed": "The master was mailed to the printer on a disc",
    "postal": "The master went to the printer through the postal service on a disc",
    "usps": "A disc with the master went to the printer via usps",
    "hand delivered": "The master was hand delivered to the printer's front desk",
    "by hand": "The master was carried to the printer by hand",
    "dropped off": "The master was dropped off at the printer's loading dock",
}
PARTS = ["cover", "body", "index", "insert", "ads", "toc", "endsheets", "map"]
RANGES = {"cover": (2, 4), "body": (24, 360), "index": (2, 14), "insert": (2, 16),
          "ads": (4, 48), "toc": (1, 4), "endsheets": (2, 4), "map": (2, 12), "full": (8, 480)}
COLORS = ["CMYK", "CMYK", "grayscale", "CMYK plus spot"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def altdate(d):
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def make(seed, n):
    def R(i, m):
        return int(hashlib.sha256(f"{seed}-{n}-{i}".encode()).hexdigest()[:12], 16) % m

    pub = PUBS[R(1, len(PUBS))]
    printer = f"{P1[R(2, len(P1))]} {P2[R(3, len(P2))]} {SUF[R(4, len(SUF))]}"
    method = METHODS[(n + seed) % 5]
    status = STATUSES[(n + n // 5 + seed) % 3]
    cue = CUES[method][R(70, 3)]
    scue = SCUES[status][R(71, 3)]
    layout = (n + seed) % 3

    words = [w for w in pub.split() if w.lower() != "the"]
    slug = "".join(w[0] for w in words).lower() if R(5, 2) == 0 else words[0].lower()
    style = R(6, 3)
    k = 1 + R(7, 6)
    parts = ["full"] if k == 1 else [PARTS[(R(8, 8) + i * 3) % 8] for i in range(k)]
    files = []
    sizes = []
    colors = []
    for i, part in enumerate(parts):
        ext = ["pdf", "pdf", "pdf", "indd", "eps"][R(60 + i, 5)]
        if style == 0:
            name = f"{slug}_{part}.{ext}"
        elif style == 1:
            name = f"{slug.capitalize()}-{part.capitalize()}-v{1 + R(50 + i, 4)}.{ext}"
        else:
            name = f"{slug.upper()}_{part.upper()}.{ext}"
        lo, hi = RANGES[part]
        pages = lo + R(10 + i, hi - lo + 1)
        if part == "body" and R(30, 9) == 0:
            pages = 1000 + R(31, 300)
        files.append({"name": name, "pages": pages})
        sizes.append(pages * 180 + 900 + R(40 + i, 5000))
        colors.append(COLORS[R(80 + i, 4)])

    comma = R(9, 2) == 0

    def num(v):
        return f"{v:,}" if comma else str(v)

    d = datetime.date(2024, 1, 8) + datetime.timedelta(days=R(12, 700))
    iso = d.isoformat()
    d_slot = altdate(d + datetime.timedelta(days=5 + R(13, 8)))
    d_proof = altdate(d - datetime.timedelta(days=2 + R(14, 6)))
    tm = f"{8 + R(15, 10):02d}:{R(16, 60):02d}"
    job = f"J-{seed}{n:02d}{100 + R(17, 900)}"
    po = 40000 + R(18, 50000)
    poL = ["PO", "purchase order"][R(19, 2)]
    iss = 1 + R(20, 60)
    pv = R(21, 4)
    if pv == 0:
        pubfull = f"{pub}, Issue {iss}"
    elif pv == 1:
        pubfull = f"{pub} No. {iss}"
    elif pv == 2:
        pubfull = f"{pub} (Vol {1 + R(22, 20)}, Issue {iss})"
    else:
        pubfull = pub
    start_pub = R(23, 2) == 0
    pubL = ["Publication", "Title", "Job title", "Product"][R(24, 4)]
    prL = ["Printer", "Vendor", "Press", "Send to", "Output house"][R(25, 5)]
    dateL = ["Dispatched", "Date sent", "Sent", "Dispatch date", "Ship date"][R(26, 5)]
    pagesL = ["Pages", "Pp", "Page count", "Pgs"][R(27, 4)]
    stL = ["Status", "Printer response", "Confirmation", "Receipt"][R(28, 4)]
    mL = ["Method", "Via", "Transport", "Carrier"][R(29, 4)]
    pgword = ["pages", "pp", "pg"][R(32, 3)]
    perms = list(itertools.permutations(range(3)))
    perm = perms[R(33, 6)]

    if layout == 0:
        lines = []
        if start_pub:
            lines.append(f"{pubfull} - transmittal log, job {job}")
            head = [f"{prL}: {printer}", f"{poL}: {po}"]
        else:
            lines.append(f"TRANSMITTAL LOG {job}")
            head = [f"{pubL}: {pubfull}", f"{prL}: {printer}", f"{poL}: {po}"]
        lines += head
        disp = [f"{dateL}: {iso} {tm}", f"{mL}: {SHORT[cue]}", f"{stL}: {scue}"]
        table = [f"| # | File | {pagesL} | Size KB | Colour |"]
        for i, f in enumerate(files):
            table.append(f"| {i + 1} | {f['name']} | {num(f['pages'])} | {num(sizes[i])} | {colors[i]} |")
        notes = [f"Proofs approved {d_proof}; press slot booked {d_slot}."]
        if R(34, 2) == 0:
            lines += table + disp + notes
        else:
            lines += disp + table + notes
        text = "\n".join(lines)
    elif layout == 1:
        pol = poL
        if start_pub:
            s1 = (f"{pubfull} is on job {job} ({pol} {po}); the print master was prepared for "
                  f"{printer}, which makes the film and plates.")
        else:
            s1 = (f"Prepress log, job {job} ({pol} {po}): the master for {pubfull} was prepared for "
                  f"{printer}, which makes the film and plates.")
        s2 = f"{SENT[cue]} on {iso} at {tm}."
        items = "; ".join(
            f"{f['name']} ({num(f['pages'])} {pgword}, {num(sizes[i])} KB, {colors[i]})"
            for i, f in enumerate(files))
        cnt = str(k) if R(35, 2) == 0 else ["one", "two", "three", "four", "five", "six"][k - 1]
        s3 = f"The package held {cnt} file{'s' if k > 1 else ''}: {items}."
        t = R(36, 3)
        if t == 0:
            s4 = f"At last check the job was marked {scue}."
        elif t == 1:
            s4 = f"The printer's reply so far: {scue}."
        else:
            s4 = f"Where it stands now: {scue}."
        s5 = f"Proofs were approved {d_proof} and the press slot is booked for {d_slot}."
        seq = [s1, s2, s3, s4, s5] if R(37, 2) == 0 else [s1, s2, s3, s5, s4]
        text = " ".join(seq)
    else:
        if start_pub:
            d1 = [f"{pubfull} - dispatch note, job {job}"]
        else:
            d1 = ["--- Dispatch note ---", f"{pubL}: {pubfull}"]
        d1 += [f"From: Prepress desk", f"To: {printer}", f"{poL}: {po}"]
        d2 = ["--- File manifest ---"]
        for i, f in enumerate(files):
            d2.append(f"{i + 1}. {f['name']} - {num(f['pages'])} {pgword} - {num(sizes[i])} KB - {colors[i]}")
        d3 = ["--- Carrier record ---", f"{mL}: {SHORT[cue]}", f"{dateL}: {iso}, logged {tm}"]
        d4 = ["--- Printer response ---", f"{stL}: {scue}", f"Press slot {d_slot}; proofs approved {d_proof}"]
        docs = [d2, d3, d4]
        blocks = ["\n".join(d1)] + ["\n".join(docs[j]) for j in perm]
        text = "\n\n".join(blocks)

    facts = {
        "publication": pub,
        "printer": printer,
        "method": method,
        "dispatch_date": iso,
        "receipt_status": status,
        "files": files,
    }
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = make(a.seed, n)
        c = 0
        while norm(text) in seen:
            c += 1
            text += f"\nRef {c}"
        seen.add(norm(text))
        row = {"id": f"d-s{a.seed}-t1139-{n:02d}", "sample_no": 1139, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
