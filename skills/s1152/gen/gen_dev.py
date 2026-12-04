import argparse
import hashlib
import json
import sys

HOLDERS = [
    "Quillon Depot Partners",
    "Marrow Ridge Holdings",
    "Harbor Supply Co",
    "Birch Lantern LLC",
    "Tallow Creek Farms",
    "Vesper Dental Group",
    "Ostrander Print Works",
    "Lumen Pier Logistics",
    "Cobalt Hill Bakery",
    "Northgate Textile Co",
]

TYPES = [
    ("checking", ["checking", "chk"]),
    ("savings", ["savings", "sav"]),
    ("certificate", ["certificate", "cd", "time deposit"]),
    ("money_market", ["money market", "mm"]),
]

FORMS = [
    ("Signature Card", "NA-204"),
    ("Beneficial Owner Certification", "BO-17"),
    ("Taxpayer Certification", "W9-A"),
    ("Account Agreement", "AG-09"),
    ("Funds Availability Notice", "FA-31"),
    ("Arbitration Disclosure", "AD-12"),
]

LAYOUTS = ["register", "prose", "packet"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, n, salt):
    if h(n, salt, "c") % 2:
        return f"{v:,}"
    return str(v)


def build(seed, sample_no, idx):
    key = f"{seed}-{idx}"
    holder = HOLDERS[h(seed, idx, "holder") % len(HOLDERS)]
    tname, tcues = TYPES[h(seed, idx, "type") % len(TYPES)]
    tcue = tcues[h(seed, idx, "tcue") % len(tcues)]
    deposit = 500 + (h(seed, idx, "dep") % 300000)
    verified = h(seed, idx, "ver") % 2 == 0
    signed = h(seed, idx, "sig") % 2 == 0
    nforms = 1 + h(seed, idx, "nf") % 3
    forms = []
    for j in range(nforms):
        fn, fnum = FORMS[(h(seed, idx, f"f{j}") % len(FORMS))]
        if all(f[1] != fnum for f in forms):
            forms.append((fn, fnum))
    layout = LAYOUTS[h(seed, idx, "lay") % len(LAYOUTS)]
    dep_txt = fmt_money(deposit, seed, idx)
    vcue = "identity verified" if verified else "ID pending"
    scue = "signed" if signed else "unsigned"
    form_lines = [f"{fn} ({fnum})" for fn, fnum in forms]

    if layout == "register":
        lines = [
            f"NEW ACCOUNT INTAKE  ref {key}",
            f"Applicant: {holder}  |  Product: {tcue}  |  Opening deposit: ${dep_txt}",
            f"Status: {vcue}; {scue}",
            "Forms on file: " + "; ".join(form_lines),
        ]
        text = "\n".join(lines)
    elif layout == "prose":
        text = (
            f"Intake {key}. {holder} applied for a {tcue} account opening with "
            f"${dep_txt} initial deposit. The file shows {vcue} and that the card is {scue}. "
            "Forms received: " + ", ".join(form_lines) + "."
        )
    else:
        text = (
            f"Packet {key}\n"
            f"Doc A (application): applicant {holder}, product {tcue}, deposit ${dep_txt}.\n"
            f"Doc B (ID check): {vcue}.\n"
            f"Doc C (signature page): {scue}.\n"
            "Doc D (forms index): " + "; ".join(form_lines) + "."
        )

    facts = {
        "holder_name": holder,
        "account_type": tname,
        "opening_deposit_dollars": deposit,
        "identity_verified": "yes" if verified else "no",
        "signature_present": "yes" if signed else "no",
        "forms": [{"form_name": fn, "form_number": fnum} for fn, fnum in forms],
    }
    return {"id": f"d-s{seed}-t1152-{sample_no:02d}-{idx:02d}", "sample_no": sample_no, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for i in range(a.per_task):
        row = build(a.seed, 1152, i)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
