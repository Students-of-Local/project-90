import argparse
import hashlib
import json
import sys

def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)

def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]

NAMES = [
    "Alder Quay Partners",
    "Brindle & Co",
    "Cinder Bay Holdings",
    "Dune Harbor Supply",
    "Elm Ridge Cooperative",
    "Fathom Point LLC",
    "Garnet Willow Trust",
    "Hollow Pine Ventures",
    "Ironwood Bay Co",
    "Juniper Slate Partners",
    "Kestrel Dune Holdings",
    "Larkspur Quay Co",
    "Moss Harbor Group",
    "Nettle Ridge Supply",
    "Opal Bay Partners",
    "Pinecrest Dune LLC",
    "Quarry Willow Co",
    "Rook Slate Holdings",
    "Sable Harbor Trust",
    "Tamarack Bay Co"
]

FORM_DEFS = [
    ("Signature Card", "NA-204"),
    ("Beneficial Owner Certification", "BO-17"),
    ("Taxpayer Certification", "W9-A"),
    ("Account Disclosure", "AD-11"),
    ("Service Agreement", "SA-08"),
    ("Debit Card Request", "DC-33"),
    ("Online Banking Enrollment", "OB-21"),
    ("Safe Deposit Roster", "SD-06"),
    ("Trust Certification", "TC-14"),
    ("Corporate Resolution", "CR-09")
]

ACCOUNT_TYPES = [
    ("checking", "checking"),
    ("savings", "savings"),
    ("certificate", "certificate"),
    ("money_market", "money market")
]

ID_CUES = {
    "yes": ["id verified", "identity verified", "verified"],
    "no": ["id pending", "not verified", "unverified"]
}
SIG_CUES = {
    "yes": ["signed", "signature present"],
    "no": ["unsigned", "no signature", "signature missing"]
}

DEPOSITS = [2500, 233000, 1875, 45000, 12000, 750, 98000, 3200, 67000, 15000, 5400, 31000]

def make_forms(seed, n):
    count = 1 + (h(seed, n, "fc") % 3)
    forms = []
    used = set()
    for k in range(count):
        idx = (h(seed, n, f"form{k}") + k) % len(FORM_DEFS)
        while idx in used:
            idx = (idx + 1) % len(FORM_DEFS)
        used.add(idx)
        name, num = FORM_DEFS[idx]
        forms.append({"form_name": name, "form_number": num})
    return forms

def forms_lines(forms):
    return "\n".join(f"- {f['form_name']} ({f['form_number']})" for f in forms)

def forms_inline(forms):
    return "; ".join(f"{f['form_name']} ({f['form_number']})" for f in forms)

def build_input(template, ref, holder, atype, cue, dep, idv, sig, forms, seed, n):
    dep_s = f"{dep:,}"
    id_cue = pick(ID_CUES[idv], seed, n, "id")
    sig_cue = pick(SIG_CUES[sig], seed, n, "sig")
    fl = forms_lines(forms)
    fi = forms_inline(forms)
    date = f"2025-{(h(seed,n,'m')%12)+1:02d}-{(h(seed,n,'d')%28)+1:02d}"
    if template == 0:
        return (
            f"NEW ACCOUNT APPLICATION — BRANCH INTAKE\n"
            f"Reference: {ref}\n"
            f"Applicant: {holder}\n"
            f"Account requested: {cue}\n"
            f"Initial deposit tendered: ${dep_s}\n"
            f"Identity check: {id_cue}\n"
            f"Signature: {sig_cue}\n"
            f"Forms attached:\n{fl}\n"
            f"Teller note: applicant asked for a {cue} setup and a mailed confirmation.\n"
        )
    if template == 1:
        return (
            f"BRANCH 14 — NEW ACCOUNT REGISTER\n"
            f"Date: {date}\n"
            f"Ref | Holder | Product | Deposit | ID | Signature | Forms\n"
            f"{ref} | {holder} | {cue} | ${dep_s} | {id_cue} | {sig_cue} | {fi}\n"
            f"Clerk initials: {pick(['A', 'B', 'C', 'D'], seed, n, 'clerk')}\n"
        )
    if template == 2:
        return (
            f"MEMO: Account opening worksheet\n"
            f"To: New Accounts Desk\n"
            f"Re: {ref}\n"
            f"We opened a {cue} account for {holder}. The initial deposit was ${dep_s}. The file shows {id_cue} and {sig_cue}. Enclosures: {fi}. Please route the packet to imaging after entry.\n"
        )
    if template == 3:
        return (
            f"CORE IMPORT QUEUE — BATCH 7\n"
            f"record_id,holder,product,deposit,identity,signature,forms\n"
            f'{ref},"{holder}",{cue},{dep},{id_cue},{sig_cue},"{fi}"\n'
        )
    if template == 4:
        return (
            f"NEW ACCOUNTS CHECKLIST\n"
            f"Client: {holder}\n"
            f"Product code: {cue}\n"
            f"Funding: ${dep_s}\n"
            f"Verification: {id_cue}\n"
            f"Signature page: {sig_cue}\n"
            f"Documents to file:\n{fl}\n"
        )
    if template == 5:
        return (
            f"WORK ORDER {ref}\n"
            f"Teller: {pick(['M. Voss', 'R. Hale', 'T. Ives', 'S. Wren'], seed, n, 'teller')}\n"
            f"Customer: {holder}\n"
            f"Open {cue}; deposit ${dep_s}.\n"
            f"ID status: {id_cue}. Signature status: {sig_cue}.\n"
            f"Attach and file: {fi}.\n"
        )
    if template == 6:
        return (
            f"TICKET {ref}\n"
            f"Subject: New {cue} setup for {holder}\n"
            f"Deposit amount: {dep} dollars\n"
            f"Identity: {id_cue}\n"
            f"Signature: {sig_cue}\n"
            f"Forms received: {fi}\n"
            f"Queue: imaging\n"
        )
    if template == 7:
        return (
            f"DAILY ACCOUNT LOG — {date}\n"
            f"{ref} {holder} {cue} ${dep_s} {id_cue} {sig_cue} {fi}\n"
        )
    if template == 8:
        return (
            f"ACCOUNT OPENING PACKET\n"
            f"Cover ref {ref}\n"
            f"Holder {holder}\n"
            f"Product {cue}\n"
            f"Deposit ${dep_s}\n"
            f"ID {id_cue}\n"
            f"Signature {sig_cue}\n"
            f"Enclosures:\n{fl}\n"
        )
    return (
        f"BATCH NOTE {ref}\n"
        f"Prepared for {holder}. The {cue} application lists an opening deposit of ${dep_s}. The clerk noted {id_cue} and {sig_cue}. File the following: {fi}.\n"
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for i in range(args.per_task):
        n = i
        holder = pick(NAMES, args.seed, n, "holder")
        atype, cue = ACCOUNT_TYPES[(i + h(args.seed, n, "at")) % len(ACCOUNT_TYPES)]
        dep = pick(DEPOSITS, args.seed, n, "dep")
        idv = "yes" if (i + h(args.seed, n, "idv")) % 2 == 0 else "no"
        sig = "yes" if (i + h(args.seed, n, "sigv")) % 2 == 0 else "no"
        forms = make_forms(args.seed, n)
        ref = f"NA-{1000 + i}"
        inp = build_input(i % 10, ref, holder, atype, cue, dep, idv, sig, forms, args.seed, n)
        facts = {
            "holder_name": holder,
            "account_type": atype,
            "opening_deposit_dollars": dep,
            "identity_verified": idv,
            "signature_present": sig,
            "forms": forms
        }
        row = {"id": f"v-1152-{i:02d}", "sample_no": 1152, "input": inp, "facts": facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
