import argparse
import hashlib
import json

CUSTOMERS = ["Harbor Supply Co", "Northwind Traders", "Riverside Outfitters", "Pinecrest Hardware", "Lakeview Mills", "Summit Retail Group", "Eastgate Parts", "Bluebird Trading"]
DESCS_MERCH = ["Canvas tote bag", "Ceramic mug", "Wool scarf", "Desk lamp", "Notebook set", "Water bottle"]
DESCS_MAT = ["Copper wire 12 gauge", "Steel bracket", "PVC pipe 2 inch", "Plywood sheet 4x8", "Aluminum rod", "Rubber gasket"]
CAT_CUES = {"merchandise": ["merchandise", "finished goods", "retail"], "materials": ["materials", "raw stock", "supplies"]}
DEPT = {"merchandise": "merchandise_fulfillment", "materials": "materials_fulfillment"}

def h(s):
    return hashlib.sha256(s.encode()).digest()

def pick(seq, items):
    return items[seq[0] % len(items)]

def fmt_int(n, comma):
    return f"{n:,}" if comma else str(n)

def make_row(seed, n):
    d = h(f"{seed}-{n}")
    cat = ["merchandise", "materials"][d[0] % 2]
    customer = pick(d[1:], CUSTOMERS)
    ref = f"PO-{10000 + (d[2] * 256 + d[3]) % 90000}"
    nlines = 1 + d[4] % 3
    descs = DESCS_MERCH if cat == "merchandise" else DESCS_MAT
    lines = []
    for i in range(nlines):
        dd = h(f"{seed}-{n}-l{i}")
        desc = descs[dd[0] % len(descs)]
        qty = 1 + dd[1] % 60
        price = round(0.5 + (dd[2] * 256 + dd[3]) % 4000 / 100.0, 2)
        lines.append({"description": desc, "quantity": qty, "unit_price": price})
    cue = CAT_CUES[cat][d[5] % 3]
    comma = d[6] % 2 == 0
    abbrev = d[7] % 2 == 0
    name_first = d[8] % 2 == 0
    head = f"Order request from {customer}" if name_first else f"Please route this request"
    body_lines = []
    for ln in lines:
        q = fmt_int(ln["quantity"], False)
        p = f"{ln['unit_price']:.2f}"
        if abbrev:
            body_lines.append(f"- {ln['description']}: qty {q} at ${p} each")
        else:
            body_lines.append(f"- {ln['description']}: {q} units at ${p} each")
    if name_first:
        text = f"{head}, reference {ref}. Category: {cue}.\n" + "\n".join(body_lines)
    else:
        text = f"{head} for {customer}. Reference {ref}. Category: {cue}.\n" + "\n".join(body_lines)
    if not name_first and not comma:
        text += "\nNote: please fill promptly."
    facts = {"customer": customer, "order_ref": ref, "category": cat, "lines": lines}
    return {"id": f"d-s{seed}-t1023-{n:02d}", "sample_no": 1023, "input": text, "facts": facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make_row(a.seed, n)))

if __name__ == "__main__":
    main()
