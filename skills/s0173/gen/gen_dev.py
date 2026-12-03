import argparse
import hashlib
import json
import sys

SUBJECTS = [
    ("Harbor Supply Co", "duplicate vendor payments"),
    ("Northgate Holdings LLC", "inflated contractor billing"),
    ("Bluepine Logistics", "unexplained cash transfers"),
    ("Caldera Components", "fictitious expense claims"),
    ("Meridian Retail Group", "payroll irregularities"),
    ("Summit Ridge Partners", "related-party contracts"),
]
PARTIES = [
    "Harbor Supply Co", "Northgate LLC", "Bluepine Logistics", "Oakfield Traders",
    "Cedar Point Services", "Lantern Freight", "Quill & Rowe Ltd", "Pioneer Foods",
    "Kestrel Consulting", "Ironwood Print Co",
]
DOC_TYPES = [
    ("invoice", "invoice"),
    ("bank statement", "bank statement"),
    ("ledger entry", "ledger"),
    ("contract", "contract"),
    ("receipt", "receipt"),
    ("payroll record", "payroll"),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    key = h(seed, sample_no, idx)
    subj, focus = SUBJECTS[key % len(SUBJECTS)]
    ndocs = 3 + (key // 7) % 4
    docs = []
    for j in range(ndocs):
        k = h(seed, sample_no * 100 + idx, j)
        dtype, cue = DOC_TYPES[k % len(DOC_TYPES)]
        if (k // 3) % 2 == 0:
            party = subj
            related = "yes"
        else:
            party = PARTIES[(k // 5) % len(PARTIES)]
            if party == subj:
                party = "Oakfield Traders"
            related = "no"
        month = 1 + (k // 11) % 12
        day = 1 + (k // 13) % 28
        date = f"2025-{month:02d}-{day:02d}"
        amount = 150 + (k // 17) % 240000
        doc_id = f"{dtype.split()[0][:3].upper()}-{(k // 19) % 900 + 100}"
        docs.append({
            "doc_id": doc_id, "doc_type": dtype, "cue": cue,
            "party": party, "date": date, "amount": amount,
            "related": related,
        })
    # ensure distinct doc ids
    seen = set()
    for i, d in enumerate(docs):
        if d["doc_id"] in seen:
            d["doc_id"] = d["doc_id"] + f"-{i}"
        seen.add(d["doc_id"])

    lines = [f"Investigation brief: the matter concerns {subj}, focus: {focus}."]
    lines.append("Screen the following financial document records:")
    for i, d in enumerate(docs):
        amt = f"{d['amount']:,}" if (key + i) % 2 == 0 else str(d["amount"])
        if (key + i) % 3 == 0:
            rel_text = "relates to the subject" if d["related"] == "yes" else "unrelated"
        else:
            rel_text = "linked to the subject" if d["related"] == "yes" else "no link"
        lines.append(
            f"- {d['doc_id']}: {d['cue']} from {d['party']} dated {d['date']} for {amt} dollars; {rel_text}."
        )
    text = "\n".join(lines)

    facts = {
        "investigation": {"subject": subj, "focus": focus},
        "documents": [
            {
                "doc_id": d["doc_id"], "doc_type": d["doc_type"], "party": d["party"],
                "date": d["date"], "amount": d["amount"], "related": d["related"],
            }
            for d in docs
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 173
    seen_inputs = set()
    out = []
    n = 0
    attempt = 0
    while n < args.per_task:
        text, facts = make_row(args.seed, sample_no, attempt)
        attempt += 1
        norm = " ".join(text.lower().split())
        if norm in seen_inputs:
            continue
        seen_inputs.add(norm)
        row = {
            "id": f"d-s{args.seed}-t{sample_no}-{n:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
        n += 1
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
