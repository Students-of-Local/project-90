import argparse
import hashlib
import json
import sys

SHIPPERS = ["Brightline Logistics", "Ostrava Trading Co", "Meridian Goods LLC", "Harbor Point Imports", "Kestrel Supply Inc", "Verdant Exports Ltd"]
PLACES = ["Rotterdam", "Long Beach", "Busan", "Hamburg", "Savannah", "Antwerp", "Yokohama"]
CHARGE_KINDS = [
    ("freight", "ocean freight", "freight"),
    ("freight", "air freight", "freight"),
    ("insurance", "cargo insurance", "insurance"),
    ("other", "handling", "handling"),
    ("other", "documentation", "documentation"),
    ("other", "other charge", "other charge"),
]
PAY_PHRASES = {
    "prepaid": ["prepaid", "paid by shipper"],
    "collect": ["collect", "payable at destination"],
    "third_party": ["third party", "billed to third party"],
}
METHODS = ["prepaid", "collect", "third_party"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def money(cents, comma):
    dollars = cents // 100
    frac = cents % 100
    s = f"{dollars:,}" if comma else str(dollars)
    return f"{s}.{frac:02d}"


def build(seed, n):
    k = 2 + h(seed, n, "k") % 3
    shipper = pick(SHIPPERS, seed, n, "ship")
    ref = f"SHP-{10000 + h(seed, n, 'ref') % 89999}"
    place = pick(PLACES, seed, n, "place")
    comma = h(seed, n, "comma") % 2 == 0
    abbrev = h(seed, n, "abbr") % 2 == 0
    lead = h(seed, n, "lead") % 2 == 0
    charges = []
    lines = []
    for i in range(k):
        ctype, label, cue = CHARGE_KINDS[h(seed, n, f"c{i}") % len(CHARGE_KINDS)]
        method = METHODS[h(seed, n, f"m{i}") % 3]
        cents = 1000 + h(seed, n, f"a{i}") % 200000
        amt_txt = money(cents, comma)
        pcue = pick(PAY_PHRASES[method], seed, n, f"pc{i}")
        charges.append({"charge_type": ctype, "amount": cents / 100, "payment_method": method})
        tag = "amt" if abbrev else "amount"
        lines.append(f"{label} line {i + 1}: {tag} ${amt_txt}, {pcue}")
    head = f"Freight charge statement for shipment {ref} ({shipper}, to {place})."
    body = " ".join(lines)
    text = f"{head} {body} Please arrange payment accordingly." if lead else f"Statement for {shipper}: {body} Shipment reference {ref}, destination {place}."
    facts = {"shipment_ref": ref, "charges": charges}
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = []
    for n in range(a.per_task):
        row = build(a.seed, n)
        out.append({"id": f"d-s{a.seed}-t1219-{n:02d}", "sample_no": 1219, "input": row["input"], "facts": row["facts"]})
    for r in out:
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
