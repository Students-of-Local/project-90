import argparse
import hashlib
import json

EVIDENCE = [
    ("abstract_of_title", "abstract of title"),
    ("title_insurance_commitment", "title insurance commitment"),
    ("chain_of_title", "chain of title"),
    ("tax_certificate", "tax certificate"),
    ("lien_search", "lien search"),
    ("judgment_search", "judgment search"),
    ("survey", "survey"),
    ("other", "other evidence"),
]
ROLES = [
    ("grantor", "grantor"),
    ("grantee", "grantee"),
    ("owner", "owner"),
    ("lender", "lender"),
    ("borrower", "borrower"),
    ("other", "party"),
]
NAMES = [
    "Harbor Supply Co", "Dana Okafor", "Mireille Tanaka", "Ridgeway Holdings LLC",
    "Samuel Brightwater", "Northfield Credit Union", "Priya Venkataraman",
    "Elm Street Partners Inc", "Tomasz Wierzbicki", "Golden Mesa Trust",
]
DESCS = [
    "Lot 14, Block 3, Mapleridge Addition, Cedar County",
    "Parcel 22-118-0042, Section 9, Township 4 North, Range 2 West",
    "Unit 7B, Harbor View Condominiums, Plat Book 12, Page 88",
    "The South 40 feet of Lot 6, Clark Subdivision, Ward 3",
    "Tract 5 of Westgate Estates, recorded in Book 210, Page 15",
]

def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)

def build(seed, n):
    desc = DESCS[h(seed, n, 1) % len(DESCS)]
    k_parties = 1 + h(seed, n, 2) % 3
    names = []
    for i in range(k_parties):
        names.append(NAMES[(h(seed, n, 10 + i)) % len(NAMES)])
    names = list(dict.fromkeys(names))
    roles = []
    for i, nm in enumerate(names):
        roles.append(ROLES[h(seed, n, 20 + i) % len(ROLES)])
    ev_count = 1 + h(seed, n, 3) % 3
    evs = []
    for i in range(ev_count):
        e = EVIDENCE[h(seed, n, 30 + i) % len(EVIDENCE)]
        if e not in evs:
            evs.append(e)
    style = h(seed, n, 4) % 2
    lines = []
    if style == 0:
        lines.append(f"Title search request for property: {desc}.")
        lines.append("Parties on file:")
        for nm, r in zip(names, roles):
            lines.append(f"  {nm} ({r[1]})")
        lines.append("Evidence to be provided: " + "; ".join(e[1] for e in evs) + ".")
    else:
        lines.append("Please order the following for the file.")
        lines.append(f"Legal description: {desc}")
        for nm, r in zip(names, roles):
            lines.append(f"{r[1].capitalize()} is {nm}.")
        lines.append("Requested items: " + ", ".join(e[1] for e in evs) + ".")
    text = "\n".join(lines)
    facts = {
        "property": {"description": desc},
        "parties": [{"name": nm, "role": r[0]} for nm, r in zip(names, roles)],
        "evidence_requested": [e[0] for e in evs],
    }
    return text, facts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    n = 0
    out = []
    attempts = 0
    while len(out) < a.per_task and attempts < 1000:
        attempts += 1
        text, facts = build(a.seed, n)
        n += 1
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        sn = len(out)
        out.append({
            "id": f"d-s{a.seed}-t596-{sn:02d}",
            "sample_no": 596,
            "input": text,
            "facts": facts,
        })
    for row in out:
        print(json.dumps(row))

if __name__ == "__main__":
    main()
