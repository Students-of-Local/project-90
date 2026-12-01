import argparse
import hashlib
import json

ADJ = ["Alder", "Birch", "Cedar", "Dunmore", "Elm", "Falcon", "Granite", "Harbor", "Iron", "Juniper",
       "Kestrel", "Lantern", "Maple", "Northgate", "Oakridge", "Pinecrest", "Quarry", "Riverbend",
       "Summit", "Willow"]
NOUN = ["Print", "Hollow", "Point", "Valley", "Ridge", "Creek", "Meadow", "Bay", "Field", "Stone",
        "Lake", "Hill", "Forge", "Mill", "Crossing", "Orchard", "Harvest", "Trail", "Peak", "Dock"]
KIND = ["Shop", "Farms", "Tools", "Supply", "Foods", "Partners", "Works", "Goods", "Services",
        "Traders", "Builders", "Co"]
TOTAL = len(ADJ) * len(NOUN) * len(KIND)
STRIDE = 1237
OFF = 311

BOOK_CUES = {
    "cash": ["books are kept on the cash method", "books use the cash method"],
    "accrual": ["books are kept on the accrual method", "books use the accrual method"],
    "hybrid": ["books are kept on the hybrid method", "books use the hybrid method"],
}
RET_CUES = {
    "cash": ["return was filed on the cash method", "return uses the cash method"],
    "accrual": ["return was filed on the accrual method", "return uses the accrual method"],
    "hybrid": ["return was filed on the hybrid method", "return uses the hybrid method"],
}
CHANGE_CUES = {
    "changed": [("changed its method", "the taxpayer {}"), ("method was changed", "the {}")],
    "unchanged": [("no change in method", "there was {}"), ("kept the same method", "the taxpayer {}")],
}
CONSENT_CUES = {
    "consent_filed": ["consent was filed", "consent was obtained"],
    "no_consent": ["no consent was filed", "consent was not requested"],
}
METHODS = ["cash", "accrual", "hybrid"]
THRESH = [25000, 26000, 27000, 29000, 30000, 31000]

HEADS = [
    "Examiner file for {n}.",
    "Taxpayer: {n}.",
    "Subject of this examination is {n}.",
    "Desk review of {n}.",
    "File opened on {n}.",
]
BOOK_PRE = ["Records show that the ", "Per the workpapers, the ", "The examiner notes the ", "On review, the "]
RET_PRE = ["The ", "Also, the ", "Per the filed forms, the ", "We found the "]


def fmt_num(v, flag):
    return f"{v:,}" if flag else str(v)


def make(seed, n):
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    gi = (OFF + (seed * 10 + n) * STRIDE) % TOTAL
    a = gi % len(ADJ)
    b = (gi // len(ADJ)) % len(NOUN)
    c = gi // (len(ADJ) * len(NOUN))
    name = f"{ADJ[a]} {NOUN[b]} {KIND[c]}"
    kind = (n + seed * 2) % 5
    t = THRESH[h[1] % len(THRESH)]
    small = h[3] % 3 == 0
    if kind == 0:
        books = METHODS[h[0] % 3]
        ret = [m for m in METHODS if m != books][h[4] % 2]
        change, consent = "unchanged", "no_consent"
        r = t - 500 * (h[2] % 40) if not small else 300 + 50 * (h[2] % 100)
        if h[5] % 3 == 0:
            r = t + 500 * (1 + h[2] % 60)
    elif kind == 1:
        books = ret = METHODS[h[0] % 3]
        change, consent = "changed", "no_consent"
        r = t - 500 * (h[2] % 40) if not small else 300 + 50 * (h[2] % 100)
        if h[5] % 2 == 0:
            r = t + 500 * (1 + h[2] % 60)
    else:
        if kind == 2:
            books = ret = "accrual"
            r = t + 500 * (1 + h[2] % 90)
        elif kind == 3:
            books = ret = "cash"
            r = t + 500 * (1 + h[2] % 90)
        else:
            books = ret = "cash"
            r = t - 500 * (h[2] % 40) if not small else 300 + 50 * (h[2] % 100)
        if h[5] % 4 == 0:
            change, consent = "changed", "consent_filed"
        else:
            change = "unchanged"
            consent = "consent_filed" if h[6] % 5 == 0 else "no_consent"
    if r <= 0:
        r = 400
    facts = {
        "taxpayer": name,
        "method_books": books,
        "method_return": ret,
        "change": change,
        "consent": consent,
        "receipts_thousands": r,
        "threshold_thousands": t,
    }
    # build text
    head = HEADS[h[7] % len(HEADS)].format(n=name)
    bc = BOOK_CUES[books][h[8] % 2]
    s_books = BOOK_PRE[h[9] % len(BOOK_PRE)] + bc + "."
    rc = RET_CUES[ret][h[10] % 2]
    s_ret = RET_PRE[h[11] % len(RET_PRE)] + rc + "."
    cc, wrap = CHANGE_CUES[change][h[12] % 2]
    s_change = wrap.format(cc)
    s_change = s_change[0].upper() + s_change[1:] + " this year." if h[13] % 2 == 0 else s_change[0].upper() + s_change[1:] + "."
    consent_cue = CONSENT_CUES[consent][h[14] % 2]
    s_consent = "Consent status: " + consent_cue + "."
    rs = fmt_num(r, h[15] % 2 == 0)
    ts = fmt_num(t, h[16] % 2 == 0)
    recv_forms = [
        f"Average annual gross receipts were ${rs} thousand.",
        f"Gross receipts averaged {rs} (in thousands of dollars) per year.",
        f"Average annual gross receipts: {rs} thousand dollars.",
    ]
    thr_forms = [
        f"The statutory threshold for the cash method is ${ts} thousand.",
        f"Statutory gross receipts threshold for the cash method: {ts} (in thousands of dollars).",
        f"The cash method threshold under the statute stands at {ts} thousand dollars.",
    ]
    s_recv = recv_forms[h[17] % 3]
    s_thr = thr_forms[h[18] % 3]
    mid = [s_books, s_ret, s_change, s_consent]
    order = h[19] % 4
    if order == 1:
        mid = [s_ret, s_books, s_change, s_consent]
    elif order == 2:
        mid = [s_books, s_ret, s_consent, s_change]
    elif order == 3:
        mid = [s_change, s_consent, s_books, s_ret]
    tail = [s_recv, s_thr] if h[20] % 2 == 0 else [s_thr, s_recv]
    parts = [head] + mid + tail
    sep = " " if h[21] % 2 == 0 else "\n"
    text = sep.join(parts)
    return {"id": f"d-s{seed}-t124-{n:02d}", "sample_no": 124, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make(a.seed, n)))


main()
