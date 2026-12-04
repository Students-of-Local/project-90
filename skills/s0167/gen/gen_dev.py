import argparse
import hashlib
import json

POOL = [
    ("lithium-ion battery packs", "8507.60"), ("cotton knit t-shirts", "6109.10"),
    ("stainless steel cookware", "7323.93"), ("LED luminaires", "9405.42"),
    ("ceramic tableware", "6911.10"), ("bicycle frames", "8714.91"),
    ("electric motors", "8501.10"), ("hydraulic pumps", "8413.50"),
    ("leather handbags", "4202.21"), ("wooden furniture parts", "9403.91"),
    ("plastic storage containers", "3924.10"), ("aluminum extrusions", "7604.21"),
    ("men's woven trousers", "6203.42"), ("steel fasteners", "7318.15"),
    ("rubber gaskets", "4016.93"), ("ball bearings", "8482.10"),
    ("solar charge controllers", "8504.40"), ("running shoes", "6404.11"),
    ("glass jars", "7010.90"), ("wire harnesses", "8544.30"),
    ("toy building sets", "9503.00"), ("olive oil, bulk", "1509.20"),
    ("frozen shrimp", "0306.17"), ("office chairs", "9401.31"),
]
ORIGINS = ["Vietnam", "China", "Malaysia", "Turkey", "Mexico", "India", "Germany",
           "Thailand", "Indonesia", "Portugal"]
PORTS = ["Long Beach", "Savannah", "Newark", "Houston", "Seattle", "Norfolk", "Oakland"]
BASES = [0, 1.5, 2.5, 3.4, 4.9, 5, 6.5, 7.5, 8, 10, 12.5, 16, 20, 17.6, 2]
ADDS = [0, 0, 0, 7.5, 10, 25, 15, 3.5, 25, 0, 50, 20]
UNITS = ["pcs", "units", "sets", "pairs"]
QTYS = [12, 24, 40, 50, 60, 100, 120, 150, 200, 250, 300, 480, 500, 1000]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def below(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(d[:12], 16) % m

    def pick(self, xs):
        return xs[self.below(len(xs))]

    def chance(self, pct):
        return self.below(100) < pct

    def shuffle(self, xs):
        xs = list(xs)
        for i in range(len(xs) - 1, 0, -1):
            j = self.below(i + 1)
            xs[i], xs[j] = xs[j], xs[i]
        return xs

    def digits(self, k):
        return "".join(str(self.below(10)) for _ in range(k))


def money(v, commas, dec):
    if v == int(v) and not dec:
        return f"{int(v):,}" if commas else str(int(v))
    return f"{v:,.2f}" if commas else f"{v:.2f}"


def rate(r, word):
    s = f"{r:g}"
    return f"{s} percent" if word else f"{s}%"


def make_sid(r):
    t = r.below(4)
    if t == 0:
        return "SH-" + r.digits(5)
    if t == 1:
        return "SHP" + r.digits(6)
    if t == 2:
        return "BR-" + r.pick(["AX", "KT", "MZ", "QL", "RV"]) + "-" + r.digits(4)
    return "ENT-" + r.digits(7)


def make_case(seed, n):
    r = R(seed, n)
    sid = make_sid(r)
    layout = (n + seed) % 3
    k = 1 + r.below(6)
    if n % 5 == 0:
        k = 1 + r.below(2)
    order = r.shuffle(list(range(len(POOL))))
    used = order[:k]
    extra = order[k:k + 1 + r.below(3)]
    commas = r.chance(55)
    dec = r.chance(25)
    ten = r.chance(40)
    word = r.chance(35)

    def code_for(idx):
        base = POOL[idx][1]
        return base + "." + r.digits(4 if ten else 2)

    items = []
    for idx in used:
        qty = r.pick(QTYS)
        price = 2 + r.below(120) + r.pick([0, 0, 0, 25, 50, 75]) / 100.0
        value = round(qty * price, 2)
        items.append({
            "desc": POOL[idx][0], "code": code_for(idx), "qty": qty, "price": price,
            "value": value, "g": r.pick(BASES), "a": r.pick(ADDS), "unit": r.pick(UNITS),
        })
    extras = [{"code": code_for(i), "g": r.pick(BASES), "a": r.pick(ADDS)} for i in extra]
    sched = r.shuffle(items + extras)
    origin = r.pick(ORIGINS)
    port = r.pick(PORTS)
    inv = "INV-" + r.digits(4)
    first = r.chance(50)
    qty_l = r.pick(["Qty", "Quantity", "Units"])
    val_l = r.pick(["Line value (USD)", "Declared value", "Extended value", "Total USD", "Customs value"])
    code_l = r.pick(["HTS", "HTSUS", "Tariff no."])
    gen_l = r.pick(["General rate", "Base duty", "MFN rate", "Column 1 General"])
    add_l = r.pick(["Additional tariff", "Sec. 301 add'l", "Add'l duty", "Surcharge rate"])
    m = lambda v: money(v, commas, dec)
    out = []

    if layout == 0:
        if first:
            out.append(f"{sid} COMMERCIAL INVOICE {inv} dated 2024-{1 + r.below(12):02d}-{1 + r.below(28):02d}")
        else:
            out.append(f"COMMERCIAL INVOICE {inv}   Shipment: {sid}")
        out.append(f"Origin: {origin}   Port of entry: {port}   Terms: {r.pick(['FOB', 'CIF', 'FCA', 'EXW'])}")
        cols = ["desc", "qty", "price"]
        if r.chance(50):
            cols = r.shuffle(cols)
        names = {"desc": "Description", "qty": qty_l, "price": "Unit price"}
        out.append(" | ".join(["Ln", code_l] + [names[c] for c in cols] + [val_l]))
        for i, it in enumerate(items, 1):
            cell = {"desc": it["desc"], "qty": str(it["qty"]), "price": money(it["price"], commas, dec)}
            out.append(" | ".join([str(i), it["code"]] + [cell[c] for c in cols] + [m(it["value"])]))
        out.append(f"Cartons: {2 + r.below(60)}   Gross weight: {100 + r.below(4000)} kg")
        if r.chance(50):
            out.append(f"Freight and insurance (not part of customs value): {m(float(100 + r.below(1500)))}")
        out.append("")
        out.append("TARIFF EXCERPT")
        swap = r.chance(40)
        out.append(" | ".join([code_l, add_l, gen_l] if swap else [code_l, gen_l, add_l]))
        for s in sched:
            a, g = rate(s["a"], False), rate(s["g"], False)
            out.append(" | ".join([s["code"], a, g] if swap else [s["code"], g, a]))
    elif layout == 1:
        if first:
            out.append(f"{sid} is a {r.pick(['ocean', 'air', 'truck'])} shipment from {origin} entered at {port}.")
        else:
            out.append(f"The broker received the file for {sid}, an import from {origin} entering at {port}.")
        out.append(f"Its commercial invoice {inv} lists {k} line{'s' if k > 1 else ''}.")
        for i, it in enumerate(items, 1):
            if r.chance(50):
                out.append(f"Line {i}: {it['qty']} {it['unit']} of {it['desc']}, HTS {it['code']}, at ${money(it['price'], commas, dec)} each, declared at ${m(it['value'])}.")
            else:
                out.append(f"Line {i} is {it['desc']} under tariff code {it['code']}: {it['qty']} {it['unit']} billed at ${money(it['price'], commas, dec)} apiece for a declared value of ${m(it['value'])}.")
        out.append("The tariff schedule says the following.")
        for s in sched:
            out.append(f"For {s['code']} the {gen_l.lower()} is {rate(s['g'], word)} and the {add_l.lower()} is {rate(s['a'], word)}.")
        out.append(f"Freight was billed separately and is not dutiable; the carrier counted {2 + r.below(60)} cartons.")
    else:
        out.append(f"{sid} - entry packet" if first else f"Entry packet for shipment {sid}")
        out.append("")
        out.append(f"--- Document 1: Commercial invoice {inv} (seller in {origin}) ---")
        for i, it in enumerate(items, 1):
            out.append(f"{i}) {it['desc']}; HTS {it['code']}; {it['qty']} @ ${money(it['price'], commas, dec)} = ${m(it['value'])}")
        out.append("")
        out.append(f"--- Document 2: Packing note, port {port} ---")
        out.append(f"{2 + r.below(60)} cartons, gross weight {100 + r.below(4000)} kg. Ocean freight is invoiced apart from the goods and is not dutiable.")
        out.append("")
        out.append("--- Document 3: Broker tariff worksheet extract ---")
        for s in sched:
            out.append(f"{s['code']}: {gen_l.lower()} {rate(s['g'], word)}; {add_l.lower()} {rate(s['a'], word)}")

    facts = {
        "shipment_id": sid,
        "lines": [{
            "declared_value": (int(it["value"]) if it["value"] == int(it["value"]) else it["value"]),
            "base_rate": float(it["g"]),
            "additional_rate": float(it["a"]),
        } for it in items],
    }
    return "\n".join(out), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_case(a.seed, n)
        print(json.dumps({"id": f"d-s{a.seed}-t167-{n:02d}", "sample_no": 167,
                          "input": text, "facts": facts}))


main()
