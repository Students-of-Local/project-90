import argparse
import hashlib
import json
import sys

KIND_POOL = ["statute", "case_law", "policy_clause"]
KIND_PHRASE = {
    "statute": "a section",
    "case_law": "a case holding",
    "policy_clause": "a policy clause",
}
APPLIES_YES = "applies"
APPLIES_NO = "does not apply"

SOURCE_TITLES = [
    "Harlow Code Annotated",
    "Merrick Title Practice Manual",
    "Varen Insurance Code",
    "Ketta Case Digest",
    "Orin Statutes Annotated",
    "Bramwell Title Standards",
    "Cortal Insurance Policy Manual",
    "Dessa Code Annotated",
    "Fenwick Case Law Reporter",
    "Galen Title Examination Guide",
]

JURISDICTIONS = [
    "State of Varen",
    "Province of Ketta",
    "State of Orin",
    "Province of Bramwell",
    "State of Cortal",
    "Province of Dessa",
    "State of Fenwick",
    "Province of Galen",
    "State of Harlow",
    "Province of Merrick",
]

STATUTE_CITES = [
    "Sec. 4.12",
    "Sec. 7.03",
    "Sec. 12.9",
    "Sec. 2.18",
    "Sec. 9.44",
    "Sec. 6.27",
    "Sec. 11.5",
    "Sec. 3.31",
]

CASE_CITES = [
    "Dunmore v. Ostrava Mutual",
    "Ketta v. Orin Holdings",
    "Varen v. Cortal Trust",
    "Bramwell v. Dessa Bank",
    "Fenwick v. Galen Assurance",
    "Harlow v. Merrick Title",
    "Orin v. Varen Casualty",
    "Cortal v. Bramwell Mutual",
]

POLICY_CITES = [
    "Policy Clause 3.2",
    "Coverage Clause 8.1",
    "Clause 5.4",
    "Policy 11.7",
    "Coverage Clause 2.6",
    "Policy Clause 9.3",
    "Clause 4.8",
    "Policy 6.1",
]

PENALTIES = [0, 1250, 5000, 12500, 25000, 30000, 47500, 60000, 75000, 100000, 150000, 250000]
NOTICE_DAYS = [0, 7, 14, 21, 30, 45, 60, 90]
EFFECTIVE_YEARS = list(range(1998, 2023))
EDITION_YEARS = list(range(2015, 2025))
FILE_PREFIXES = ["TE", "EX", "COV", "DIG", "REG", "MEMO", "WO", "RAW", "LOG", "TP"]


def digest(seed, i):
    return hashlib.sha256(f"{seed}-{i}".encode()).digest()


def pick(seq, d, idx):
    return seq[d[idx] % len(seq)]


def fmt_money(n):
    return f"${n:,}"


def build_row(seed, i):
    d = digest(seed, i)
    source_title = pick(SOURCE_TITLES, d, 0)
    edition_year = pick(EDITION_YEARS, d, 1)
    num = 2 + (d[2] % 3)
    provisions = []
    for j in range(num):
        kind = KIND_POOL[(i + j) % 3]
        if kind == "statute":
            citation = pick(STATUTE_CITES, d, 3 + j * 7)
        elif kind == "case_law":
            citation = pick(CASE_CITES, d, 3 + j * 7)
        else:
            citation = pick(POLICY_CITES, d, 3 + j * 7)
        jurisdiction = pick(JURISDICTIONS, d, 4 + j * 7)
        effective_year = pick(EFFECTIVE_YEARS, d, 5 + j * 7)
        penalty = pick(PENALTIES, d, 6 + j * 7)
        notice = pick(NOTICE_DAYS, d, 7 + j * 7)
        applies = "yes" if (i + j) % 2 == 0 else "no"
        provisions.append({
            "citation": citation,
            "kind": kind,
            "jurisdiction": jurisdiction,
            "effective_year": effective_year,
            "penalty_amount": penalty,
            "notice_days": notice,
            "applies": applies,
            "kind_phrase": KIND_PHRASE[kind],
            "applies_phrase": APPLIES_YES if applies == "yes" else APPLIES_NO,
        })
    return {
        "source_title": source_title,
        "edition_year": edition_year,
        "provisions": provisions,
        "file_no": f"{FILE_PREFIXES[i % 10]}-{d[8]:02x}{d[9]:02x}",
        "matter": f"Matter {d[10]:02x}-{d[11]:02x}",
    }


def t1(d):
    lines = [
        f"Title Examination Packet — File {d['file_no']}",
        f"Reference work consulted: {d['source_title']}, {d['edition_year']} edition.",
        "Abstract of provisions for the examiner's ready reference:",
    ]
    for idx, p in enumerate(d["provisions"], 1):
        lines.append(
            f"{idx}. {p['citation']} — {p['kind_phrase']} in {p['jurisdiction']}; "
            f"effective {p['effective_year']}; penalty {fmt_money(p['penalty_amount'])}; "
            f"notice {p['notice_days']} days; {p['applies_phrase']} to the stated matter."
        )
    return "\n".join(lines)


def t2(d):
    lines = [
        "Insurance Coverage Review Worksheet",
        f"Policy reference: {d['source_title']} ({d['edition_year']})",
        f"Matter: {d['matter']}",
    ]
    for p in d["provisions"]:
        lines.append(
            f"- {p['citation']}: {p['kind_phrase']}; jurisdiction {p['jurisdiction']}; "
            f"effective {p['effective_year']}; limit {fmt_money(p['penalty_amount'])}; "
            f"notice {p['notice_days']} days; {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t3(d):
    lines = [
        f"Annotated excerpt from {d['source_title']}, {d['edition_year']} ed.",
        f"Prepared for examination file {d['file_no']}.",
    ]
    for p in d["provisions"]:
        lines.append(
            f"Marginal note — {p['citation']} ({p['kind_phrase']}), {p['jurisdiction']}, "
            f"effective {p['effective_year']}, penalty {fmt_money(p['penalty_amount'])}, "
            f"notice {p['notice_days']} days; {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t4(d):
    lines = [
        f"Case and statute digest — {d['source_title']} ({d['edition_year']})",
        f"Searcher's abstract for {d['matter']}.",
    ]
    for p in d["provisions"]:
        lines.append(
            f"{p['citation']} — {p['kind_phrase']}; {p['jurisdiction']}; "
            f"effective year {p['effective_year']}; penalty amount {fmt_money(p['penalty_amount'])}; "
            f"notice period {p['notice_days']} days; {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t5(d):
    lines = [
        "Legal Provisions Register",
        f"Reference: {d['source_title']}, {d['edition_year']}",
        "Citation | Kind | Jurisdiction | Effective | Penalty | Notice | Applies",
    ]
    for p in d["provisions"]:
        lines.append(
            f"{p['citation']} | {p['kind_phrase']} | {p['jurisdiction']} | "
            f"{p['effective_year']} | {fmt_money(p['penalty_amount'])} | "
            f"{p['notice_days']} | {p['applies_phrase']}"
        )
    return "\n".join(lines)


def t6(d):
    lines = [
        "MEMORANDUM",
        f"To: Examination file {d['file_no']}",
        "From: Title abstractor",
        f"Re: {d['matter']}",
        f"Reference: {d['source_title']}, {d['edition_year']}.",
    ]
    for p in d["provisions"]:
        lines.append(
            f"The {p['kind_phrase']} at {p['citation']} in {p['jurisdiction']} "
            f"took effect in {p['effective_year']}, carries a penalty of "
            f"{fmt_money(p['penalty_amount'])}, requires {p['notice_days']} days notice, "
            f"and {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t7(d):
    lines = [
        f"Work Order Packet — {d['file_no']}",
        f"Code reference: {d['source_title']} ({d['edition_year']})",
        "Schedule of provisions:",
    ]
    for p in d["provisions"]:
        lines.append(
            f"Line {p['citation']}: {p['kind_phrase']}, {p['jurisdiction']}, "
            f"effective {p['effective_year']}, penalty {fmt_money(p['penalty_amount'])}, "
            f"notice {p['notice_days']} days, {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t8(d):
    lines = [
        f"Codebook for {d['source_title']} ({d['edition_year']})",
        "Fields: citation, kind, jurisdiction, effective year, penalty, notice days, applies.",
        "Data rows:",
    ]
    for p in d["provisions"]:
        lines.append(
            f"{p['citation']} ; {p['kind_phrase']} ; {p['jurisdiction']} ; "
            f"{p['effective_year']} ; {fmt_money(p['penalty_amount'])} ; "
            f"{p['notice_days']} ; {p['applies_phrase']}"
        )
    return "\n".join(lines)


def t9(d):
    lines = [
        "Delivery Log — Reference Materials",
        f"Shipment to examination unit {d['file_no']}",
        f"Book: {d['source_title']}, {d['edition_year']}",
    ]
    for p in d["provisions"]:
        lines.append(
            f"Item {p['citation']}: {p['kind_phrase']}; jurisdiction {p['jurisdiction']}; "
            f"effective {p['effective_year']}; penalty {fmt_money(p['penalty_amount'])}; "
            f"notice {p['notice_days']} days; {p['applies_phrase']}."
        )
    return "\n".join(lines)


def t10(d):
    lines = [
        f"Title Plant Abstract — {d['file_no']}",
        f"Source: {d['source_title']}, {d['edition_year']}",
        "Entries:",
    ]
    for p in d["provisions"]:
        lines.append(
            f"{p['citation']} ({p['kind_phrase']}) — {p['jurisdiction']} — "
            f"effective {p['effective_year']} — penalty {fmt_money(p['penalty_amount'])} — "
            f"notice {p['notice_days']} days — {p['applies_phrase']}."
        )
    return "\n".join(lines)


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        data = build_row(args.seed, i)
        template = TEMPLATES[i % len(TEMPLATES)]
        inp = template(data)
        facts = {
            "reference": {
                "source_title": data["source_title"],
                "edition_year": data["edition_year"],
            },
            "provisions": [
                {
                    "citation": p["citation"],
                    "kind": p["kind"],
                    "jurisdiction": p["jurisdiction"],
                    "effective_year": p["effective_year"],
                    "penalty_amount": p["penalty_amount"],
                    "notice_days": p["notice_days"],
                    "applies": p["applies"],
                }
                for p in data["provisions"]
            ],
        }
        row_id = f"v-599-{i:02d}-{data['file_no']}"
        print(json.dumps({"id": row_id, "sample_no": 599, "input": inp, "facts": facts}))


if __name__ == "__main__":
    main()
