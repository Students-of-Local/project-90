import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NO = 596
TASK_ID = "9232"

EVIDENCE_TYPES = [
    "abstract_of_title",
    "title_insurance_commitment",
    "chain_of_title",
    "tax_certificate",
    "lien_search",
    "judgment_search",
    "survey",
    "other",
]

EVIDENCE_PHRASES = {
    "abstract_of_title": ["abstract of title", "abstract"],
    "title_insurance_commitment": ["title insurance", "commitment"],
    "chain_of_title": ["chain of title", "chain"],
    "tax_certificate": ["tax certificate", "tax search"],
    "lien_search": ["lien search", "liens"],
    "judgment_search": ["judgment search", "judgments"],
    "survey": ["survey", "plat"],
    "other": ["other evidence"],
}

ROLE_PHRASES = {
    "grantor": ["grantor", "seller"],
    "grantee": ["grantee", "buyer"],
    "owner": ["owner", "current owner"],
    "lender": ["lender", "mortgagee"],
    "borrower": ["borrower", "mortgagor"],
    "other": ["other", "party"],
}

NAMES = [
    "Harbor Supply Co", "Dana Okafor", "Riverbend Holdings LLC", "Maria Lindqvist",
    "Tomas Varga", "Pine Hollow Partners Inc", "Aisha Bello", "Keystone Savings Bank",
    "Grace Whitfield", "Northgate Land Trust", "Yusuf Demir", "Calloway Family Trust",
]

DESCRIPTIONS = [
    "Lot 14, Block 3, Mapleridge Addition, Cedar County",
    "Lot 7, Block 2, Elmwood Park Subdivision, Hale County",
    "The South 40 feet of Lot 22, Oakview Terrace, Plat Book 9 Page 118",
    "Parcel 0412-88-301, Section 12, Township 4 North, Range 2 West",
    "Unit 5B, Harborview Condominiums, Marion County",
    "Tract C, Sunset Acres, Pinal County, recorded in Book 31 of Maps",
]

STREET_LINE = [
    "12 Quarry Road", "340 Birch Lane", "88 Orchard Court", "1507 Mill Street",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    r = lambda salt="": h(seed, n, salt)
    desc = DESCRIPTIONS[r("d") % len(DESCRIPTIONS)]
    k_parties = 2 + (r("k") % 2)
    names = []
    start = r("nm") % len(NAMES)
    for i in range(k_parties):
        names.append(NAMES[(start + i * 3) % len(NAMES)])
    role_pool = ["grantor", "grantee", "owner", "lender", "borrower", "other"]
    roles = []
    for i in range(k_parties):
        roles.append(role_pool[(r("ro") + i * 2) % len(role_pool)])
    ev_count = 1 + (r("ev") % 3)
    ev_start = r("es") % len(EVIDENCE_TYPES)
    evidence = []
    for i in range(ev_count):
        evidence.append(EVIDENCE_TYPES[(ev_start + i * 2) % len(EVIDENCE_TYPES)])
    # dedupe evidence keeping order
    seen = set()
    ev_clean = []
    for e in evidence:
        if e not in seen:
            seen.add(e)
            ev_clean.append(e)
    evidence = ev_clean

    fmt = n % 3
    ev_words = []
    for e in evidence:
        ph = EVIDENCE_PHRASES[e]
        ev_words.append(ph[(r("ph" + e)) % len(ph)])
    if fmt == 0:
        lines = ["TITLE SEARCH REQUEST", f"Property: {desc}"]
        for nm, ro in zip(names, roles):
            ph = ROLE_PHRASES[ro]
            lines.append(f"{ph[r('rp' + nm) % len(ph)].capitalize()}: {nm}")
        lines.append("Evidence requested: " + ", ".join(ev_words))
        text = "\n".join(lines)
    elif fmt == 1:
        parts = [f"Please run a title search on {desc}."]
        for nm, ro in zip(names, roles):
            ph = ROLE_PHRASES[ro]
            parts.append(f"The {ph[r('rp' + nm) % len(ph)]} is {nm}.")
        parts.append("We need " + " and ".join(ev_words) + ".")
        text = " ".join(parts)
    else:
        docs = ["Request packet", f"Legal description: {desc}"]
        docs.append("Parties:")
        for nm, ro in zip(names, roles):
            ph = ROLE_PHRASES[ro]
            docs.append(f"  - {nm} ({ph[r('rp' + nm) % len(ph)]})")
        docs.append("Deliverables: " + "; ".join(ev_words))
        docs.append(f"Mailing address: {STREET_LINE[r('st') % len(STREET_LINE)]}")
        text = "\n".join(docs)

    facts = {
        "property": {"description": desc},
        "parties": [{"name": nm, "role": ro} for nm, ro in zip(names, roles)],
        "evidence_requested": evidence,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{FAMILY_SAMPLE_NO}-{n:02d}",
            "sample_no": FAMILY_SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
