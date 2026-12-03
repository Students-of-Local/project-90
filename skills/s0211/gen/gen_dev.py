import argparse
import hashlib
import json

REPORT_IDS = ["RPT-4417", "RPT-0932", "RPT-7710", "RPT-2285", "RPT-5059", "RPT-8123", "RPT-3346", "RPT-9014"]

NOTE_TEMPLATES = [
    "Claims log for {rid}. Paid amounts by row: {amts}. Total rows: {cnt}. Status: {status}.",
    "Adjuster batch {rid} -- {cnt} claim rows.\nPaid: {amts}\nStatus of this batch is {status}.",
    "Header {rid}\n{rows}\nRow count {cnt}; batch marked {status} by the desk.",
]

CUE_SENTENCES = {
    "submitted": ["status submitted", "sent to data processing"],
    "pending": ["status pending", "awaiting review"],
}


def pick(seed, n, k):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(h, 16)


def fmt_amount(v, use_commas):
    if use_commas and v >= 1000:
        whole = int(v)
        cents = round((v - whole) * 100)
        s = f"{whole:,}"
        if cents:
            s += f".{cents:02d}"
        return s
    if float(v).is_integer():
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def build_row(seed, n):
    rid = REPORT_IDS[pick(seed, n, 0) % len(REPORT_IDS)]
    cnt = 2 + pick(seed, n, 1) % 4
    amts = []
    for i in range(cnt):
        base = pick(seed, n, 10 + i) % 900000
        amts.append(round(base / 100.0 + 5, 2))
    status = "submitted" if pick(seed, n, 2) % 2 == 0 else "pending"
    cue = CUE_SENTENCES[status][pick(seed, n, 3) % 2]
    use_commas = pick(seed, n, 4) % 2 == 0
    amt_strs = [fmt_amount(a, use_commas) for a in amts]
    tmpl = NOTE_TEMPLATES[pick(seed, n, 5) % len(NOTE_TEMPLATES)]
    rows = "\n".join(f"Row {i+1}: paid {s}" for i, s in enumerate(amt_strs))
    text = tmpl.format(rid=rid, amts=", ".join(amt_strs), cnt=cnt, status=cue, rows=rows)
    if pick(seed, n, 6) % 3 == 0:
        text = f"Note: {cue}. " + text
    facts = {
        "report_id": rid,
        "claim_count": cnt,
        "paid_amounts": amts,
        "status_hint": status,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    n = 0
    out = []
    while len(out) < args.per_task:
        text, facts = build_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            n += 1000
            continue
        seen.add(key)
        out.append({
            "id": f"d-s{args.seed}-t211-{len(out):02d}",
            "sample_no": 211,
            "input": text,
            "facts": facts,
        })
        n += 1
    for row in out:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
