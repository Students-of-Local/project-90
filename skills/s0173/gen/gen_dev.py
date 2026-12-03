#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

HOLDERS = ["Harbor Supply Co", "Quist Holdings LLC", "Northgate Foods", "Alder Freight Inc", "Bluewater Traders", "Cedar Lane Partners", "Summit Dairy Co", "Orion Metals LLC"]
PARTIES = ["Dale Quist", "Quist Holdings LLC", "Mara Ilese", "Tobin Varga", "Pell Logistics", "Irene Sato"]
DOC_TYPES = ["bank_statement", "invoice", "cancelled_check", "payroll_register", "tax_return", "general_ledger", "expense_report", "wire_record", "email", "meeting_notes"]
CUES = {
    "bank_statement": "bank statement", "invoice": "invoice", "cancelled_check": "cancelled check",
    "payroll_register": "payroll register", "tax_return": "tax return", "general_ledger": "general ledger",
    "expense_report": "expense report", "wire_record": "wire transfer record", "email": "email correspondence",
    "meeting_notes": "meeting notes",
}
STATUS_CUES = {"in_file": ["RECEIVED", "on file"], "not_in_file": ["OUTSTANDING", "not yet obtained"]}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_case(seed, n):
    k = f"{seed}-{n}"
    subject = pick(HOLDERS, k + "s")
    parties = [pick(PARTIES, k + "p1"), pick(PARTIES, k + "p2")]
    if parties[0] == parties[1]:
        parties = parties[:1]
    y = 2020 + h(k + "y") % 5
    start = f"{y}-01-01"
    end = f"{y}-12-31"
    ndocs = 3 + h(k + "n") % 3
    docs = []
    for i in range(ndocs):
        dk = f"{k}-d{i}"
        holder = pick(HOLDERS, dk + "h")
        dtype = pick(DOC_TYPES, dk + "t")
        month = 1 + h(dk + "m") % 12
        day = 1 + h(dk + "dd") % 28
        status = "in_file" if h(dk + "st") % 2 == 0 else "not_in_file"
        docs.append({
            "doc_id": f"D-{i + 1:02d}",
            "doc_type": dtype,
            "holder": holder,
            "doc_date": f"{y}-{month:02d}-{day:02d}",
            "status": status,
        })
    facts = {
        "subject_name": subject,
        "related_parties": parties,
        "scope_start": start,
        "scope_end": end,
        "documents": docs,
    }
    lines = [f"Investigation memo: subject {subject}. Review period {start} to {end}."]
    lines.append("Related parties: " + ", ".join(parties) + ".")
    lines.append("Document tracker:")
    for d in docs:
        cue = STATUS_CUES[d["status"]][h(d["doc_id"] + k) % 2]
        lines.append(f"{d['doc_id']} | {CUES[d['doc_type']]} | holder {d['holder']} | dated {d['doc_date']} | {cue}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_case(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t173-{n:02d}",
            "sample_no": 173,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
