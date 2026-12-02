import argparse
import hashlib
import json
import datetime

KINDS = ["utility", "tax", "other"]

PAYEES = {
    "utility": [
        ("Northgate Power", "electric"),
        ("Riverbend Water District", "water"),
        ("Summit Gas Works", "gas"),
        ("Lakeshore Electric Cooperative", "electric"),
        ("Pinecrest Water Authority", "water"),
        ("Cedar Valley Gas", "gas"),
        ("Citywide Utilities Board", "utility"),
        ("Meridian Power and Light", "electric"),
    ],
    "tax": [
        ("Alder County Treasurer", "property tax"),
        ("State Department of Revenue", "sales tax"),
        ("Marlow City Finance Department", "tax"),
        ("Brookfield Township Collector", "property tax"),
        ("Oakmont Revenue Authority", "sales tax"),
        ("Hartley Parish Assessor", "property tax"),
    ],
    "other": [
        ("Harbor Supply Co", "supplies"),
        ("Quarry Lane Cleaning Co", "service"),
        ("Fenwick Printing", "supplies"),
        ("Ashby Licensing Bureau", "fee"),
        ("Granite Peak Staffing", "service"),
        ("Pellman Office Products", "supplies"),
        ("Tidewater Courier Inc", "fee"),
    ],
}

OTHER_DESC = {
    "supplies": "supplies invoice",
    "service": "service invoice",
    "fee": "fee invoice",
}

PREFIX = {
    "utility": ["ACCT-", "UA-"],
    "tax": ["NTC-", "TX-"],
    "other": ["INV-", "PO-"],
}

RATES = {
    "utility": [0, 3, 4.5, 6.5, 7, 8.25, 0],
    "tax": [0, 2, 3.5, 5, 6, 8.5, 6.25],
    "other": [0, 0, 4, 5.5, 7.5, 6, 8],
}

LATES = [0, 0, 5, 10, 12.5, 15, 25, 40, 0, 35]

AMT_RANGE = {
    "utility": (4000, 90000),
    "tax": (50000, 4800000),
    "other": (2500, 900000),
}

T_COUNT = 6


def H(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16) % mod


def money(cents, comma, dollar, plain_int):
    whole = cents // 100
    frac = cents % 100
    s = f"{whole:,}" if comma else str(whole)
    if not (plain_int and frac == 0):
        s += f".{frac:02d}"
    return ("$" if dollar else "") + s


def numval(cents):
    if cents % 100 == 0:
        return cents // 100
    return cents / 100


def build(seed, n):
    def g(tag, m):
        return H(seed, n, tag, m)

    kind = KINDS[(n + seed) % 3]
    payee, cue = PAYEES[kind][g("p", len(PAYEES[kind]))]
    if kind == "other":
        desc = OTHER_DESC[cue]
    else:
        desc = f"{cue} bill"

    lo, hi = AMT_RANGE[kind]
    base_c = lo + g("b", hi - lo)
    if g("round", 4) == 0:
        base_c = (base_c // 100) * 100
    rate = RATES[kind][g("r", len(RATES[kind]))]
    late = LATES[g("l", len(LATES))]
    late_c = int(round(late * 100))

    comma = g("c", 2) == 0
    dollar = g("d$", 3) != 0
    plain_int = g("pi", 2) == 0
    base_txt = money(base_c, comma, dollar, plain_int)
    late_txt = money(late_c, comma, dollar, plain_int)
    rate_txt = str(rate) + ("%" if g("rs", 2) == 0 else " percent")

    due = datetime.date(2026, 1, 5) + datetime.timedelta(days=g("due", 420))
    due_s = due.isoformat()
    inv = (due - datetime.timedelta(days=30)).strftime("%b %d, %Y")

    prefs = PREFIX[kind]
    ref = prefs[g("pf", len(prefs))] + str(10000 + g("ref", 80000))
    chk = 10000 + g("chk", 80000)
    batch = 1 + g("batch", 60)

    rl = "Tax rate" if kind == "tax" else "Add-on rate"
    rll = rl.lower()
    lw = ["Late charge", "Past-due charge", "Late penalty"][g("lw", 3)]
    lwl = lw.lower()

    t = (n + 3 * seed) % T_COUNT
    if t == 0:
        text = (
            f"INVOICE\nFrom: {payee}\nRef: {ref}\nDescription: {desc}\n"
            f"Invoice dated {inv}\n"
            f"Billed amount (before add-ons): {base_txt}\n"
            f"{rl}: {rate_txt}\n{lw}: {late_txt}\n"
            f"Payment due: {due_s}\n"
            f"Prepare check no. {chk} from the operating account."
        )
    elif t == 1:
        text = (
            f"{payee} sent the {desc}, reference {ref}, dated {inv}. "
            f"The subtotal is {base_txt}; a {rll} of {rate_txt} applies to the subtotal, "
            f"and a {lwl} of {late_txt} has been assessed. "
            f"It is due {due_s}. Please cut the check this week; {chk} is the next check number."
        )
    elif t == 2:
        text = (
            f"Hi Dana,\n\nThe {desc} came in from {payee} today (ref {ref}). "
            f"The amount billed before add-ons is {base_txt} and the {rll} is {rate_txt}. "
            f"They also list a {lwl} of {late_txt}. It has to be paid by {due_s}. "
            f"Can you work out the total and prepare the check? Thanks, Priya"
        )
    elif t == 3:
        text = (
            f"PAYABLES PACKET - batch {batch}\n"
            f"Line 1: payee {payee} | type {desc} | ref {ref}\n"
            f"Line 2: amt {base_txt} | {rll} {rate_txt} | {lwl} {late_txt}\n"
            f"Line 3: due {due_s}\n"
            f"Notes: approved by controller; check run {chk}."
        )
    elif t == 4:
        text = (
            f"{payee}\nSTATEMENT OF ACCOUNT, issued {inv}\n"
            f"Reference: {ref}\nThis is your {desc}.\n"
            f"Current charges: {base_txt}\n"
            f"{rl} applied to current charges: {rate_txt}\n"
            f"{lw} added: {late_txt}\n"
            f"Pay by {due_s} to avoid further penalties."
        )
    else:
        text = (
            f"Voucher {batch} for {payee}: please pay the attached {desc}. "
            f"Subtotal before add-ons: {base_txt}. {rl}: {rate_txt}. "
            f"{lw}: {late_txt}. Due date {due_s}. "
            f"Memo reference to print on the check: {ref}. Check no. {chk}."
        )

    facts = {
        "payee": payee,
        "payment_kind": kind,
        "base_amount": numval(base_c),
        "tax_rate_percent": rate,
        "late_fee": numval(late_c),
        "due_date": due_s,
        "memo_ref": ref,
    }
    return {
        "id": f"d-s{seed}-t1059-{n:02d}",
        "sample_no": 1059,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
