import argparse
import hashlib
import json
import datetime

FIRST = ["Marisol", "Tobias", "Anneliese", "Devon", "Priyanka", "Gareth", "Imogen", "Rafael", "Sunita", "Callum",
         "Odette", "Hamish", "Leona", "Bastian", "Noor", "Percival", "Katya", "Dominic", "Wanjiru", "Elliot"]
LAST = ["Penhallow", "Okafor", "Lindqvist", "Marchetti", "Draycott", "Vasquez-Hale", "Tennant", "Abernathy", "Kowalczyk",
        "Fairweather", "Nakamura", "Oyelaran", "Brightwater", "Castellane", "Hollis", "Ravensdale", "Mbeki", "Thorncroft",
        "Delacroix", "Pemberton"]
DOMAINS = ["example.com", "example.org", "mail.example.net", "inbox.example.com"]
CARRIERS = ["Northwind Express", "Bluepeak Couriers", "Meridian Parcel", "Kestrel Logistics", "Sandpiper Post",
            "Ironwood Freight", "Quickstep Delivery", "Harborline Cargo"]
CITIES = ["Dunmore", "Alder Creek", "Fenwick Bay", "Port Halden", "Larkspur", "Westmere", "Marlow Heights", "Tidewater",
          "Brindle Falls", "Oakhaven", "Stonebridge", "Cedar Ridge"]
STREETS = ["Linden Row", "Quarry Lane", "Mill Street", "Heron Way", "Birchwood Avenue", "Station Road"]
# (name, low price, high price) in whole currency units
ITEMS = [
    ("Trail Kettle 1L", 18, 40), ("Insulated Mug", 9, 22), ("Canvas Daypack", 35, 90),
    ("Merino Hiking Socks", 12, 30), ("LED Headlamp", 15, 55), ("Bamboo Cutting Board", 14, 38),
    ("Ceramic Pour-Over Set", 28, 70), ("Steel Water Bottle", 11, 27), ("Wireless Earbuds", 45, 160),
    ("Desk Lamp Pro", 30, 85), ("Yoga Mat Thick", 20, 48), ("Cast Iron Skillet", 24, 60),
    ("Weekend Duffel", 50, 140), ("Mechanical Keyboard", 70, 190), ("27-inch Monitor", 280, 640),
    ("Espresso Grinder", 90, 260), ("Ultrabook 14-inch", 900, 1900), ("Standing Desk Frame", 450, 1100),
]
STATUS_PATTERN = ["paid", "paid", "unpaid", "partially_paid", "paid", "paid", "partially_paid", "unpaid", "paid", "paid"]
STATUS_CUES = {
    "paid": ["paid in full", "payment captured", "payment received"],
    "partially_paid": ["partial payment", "partially paid"],
    "unpaid": ["payment pending", "unpaid"],
}
CURRENCIES = ["USD", "EUR", "GBP"]
CUR_CUES = {"USD": ["USD", "US dollars"], "EUR": ["EUR", "euros"], "GBP": ["GBP", "pounds sterling"]}
SYMS = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}
PREFIXES = ["ORD", "WEB", "EC", "SO"]
SUFFIXES = [
    "",
    "Task: draft the confirmation e-mail for this order.",
    "Please prepare the customer's order and shipment confirmation e-mail from the above.",
    "Customer service needs the confirmation notice sent out today.",
    "",
    "Write the e-mail that confirms the completed transaction and the shipment.",
]


def H(seed, i, tag):
    return int(hashlib.sha256(f"{seed}-{i}-{tag}".encode()).hexdigest()[:12], 16)


def money(c, comma):
    whole = c // 100
    frac = c % 100
    w = f"{whole:,}" if comma else str(whole)
    return f"{w}.{frac:02d}"


def build(seed, i):
    g = lambda tag, mod: H(seed, i, tag) % mod
    first = FIRST[g("f", len(FIRST))]
    last = LAST[g("l", len(LAST))]
    name = f"{first} {last}"
    es = g("es", 4)
    fl, ll = first.lower(), last.lower()
    local = [f"{fl[0]}.{ll}", f"{fl}.{ll}", f"{fl}{ll}", f"{ll}.{fl[0]}"][es]
    email = f"{local}@{DOMAINS[g('dom', len(DOMAINS))]}"
    onum = f"{PREFIXES[g('pre', 4)]}-{10000 + g('on', 890000)}"
    base = datetime.date(2025, 1, 1) + datetime.timedelta(days=g("d", 700))
    ship = base + datetime.timedelta(days=1 + g("sd", 4))
    eta = ship + datetime.timedelta(days=2 + g("ed", 6))
    status = STATUS_PATTERN[(i + seed * 3) % 10]
    scue = STATUS_CUES[status][g("sc", len(STATUS_CUES[status]))]
    cur = CURRENCIES[(i + seed * 4 + i // 3) % 3]
    ccue = CUR_CUES[cur][g("cc", 2)]
    carrier = CARRIERS[g("car", len(CARRIERS))]
    letters = "ABCDEFGHJKLMNPRSTVWXZ"
    t1, t2 = letters[g("t1", len(letters))], letters[g("t2", len(letters))]
    tdig = str(1000000 + g("td", 90000000))[: 7 + g("tl", 3)]
    trk = f"{t1}{t2}{tdig}" if g("ts", 2) == 0 else f"{t1}{t2}-{tdig}"
    city = CITIES[g("city", len(CITIES))]
    # items
    n = 1 + g("n", 4)
    start = g("s", len(ITEMS))
    chosen = [ITEMS[(start + k * 7) % len(ITEMS)] for k in range(n)]
    qtys = [1 + g(f"q{k}", 4) for k in range(n)]
    prices = []
    for k, (nm, lo, hi) in enumerate(chosen):
        c = lo * 100 + g(f"p{k}", (hi - lo) * 100)
        if c % 10 == 0:
            c += 3
        prices.append(c)
    guard = 0
    while True:
        total = sum(q * p for q, p in zip(qtys, prices))
        if total % 10 != 0 and all(p % 10 != 0 for p in prices):
            break
        prices[0] += 1
        guard += 1
        if guard > 50:
            break
    comma = g("comma", 2) == 1
    d = {
        "name": name, "email": email, "onum": onum, "odate": base.isoformat(), "scue": scue, "ccue": ccue,
        "cur": cur, "sym": SYMS[cur], "carrier": carrier, "trk": trk, "ship": ship.isoformat(),
        "eta": eta.isoformat(), "city": city,
        "items": [(chosen[k][0], qtys[k], prices[k]) for k in range(n)], "total": total, "comma": comma,
        "namefirst": g("nf", 2) == 0, "g": g,
    }
    facts = {
        "order_number": onum, "customer_name": name, "customer_email": email, "order_date": base.isoformat(),
        "payment_status": status,
        "shipment": {"carrier": carrier, "tracking_number": trk, "ship_date": ship.isoformat(),
                     "estimated_delivery": eta.isoformat(), "destination_city": city},
        "items": [{"name": chosen[k][0], "quantity": qtys[k], "unit_price": prices[k] / 100} for k in range(n)],
        "order_total": total / 100,
        "currency": cur,
    }
    return d, facts


def sku(d, k):
    g = d["g"]
    return f"{chr(65 + g(f'sk{k}', 26))}{chr(65 + g(f'sj{k}', 26))}-{1000 + g(f'sn{k}', 9000)}"


def render_table(d):
    g = d["g"]
    m = lambda c: money(c, d["comma"])
    olab = ["Order No.", "Order ref", "Order #"][g("ol", 3)]
    dlab = ["Placed", "Order date"][g("dl", 2)]
    qlab = ["Qty", "Quantity", "Units"][g("ql", 3)]
    tlab = ["Order total", "Grand total"][g("tl2", 2)]
    tr = ["Tracking no.", "Tracking number", "AWB"][g("trl", 3)]
    etl = ["ETA", "Est. delivery", "Expected delivery"][g("etl", 3)]
    lines = []
    if d["namefirst"]:
        lines.append(f"{d['name']} | {d['email']} | web store export, fulfilment queue")
    else:
        lines.append("WEBSTORE ORDER EXPORT (fulfilment queue)")
        lines.append(f"Customer: {d['name']} | Email: {d['email']}")
    lines.append(f"{olab}: {d['onum']} | {dlab}: {d['odate']} | Payment: {d['scue']} | Currency: {d['ccue']}")
    lines.append(f"Ln | SKU | Description | {qlab} | Unit price | Line amt")
    for k, (nm, q, p) in enumerate(d["items"]):
        lines.append(f"{k + 1} | {sku(d, k)} | {nm} | {q} | {m(p)} | {m(p * q)}")
    lines.append(f"{tlab}: {m(d['total'])}")
    lines.append(f"Ship via {d['carrier']} | {tr} {d['trk']} | Shipped {d['ship']} | {etl} {d['eta']} | "
                 f"Deliver to: {d['city']} | Street {10 + g('st', 80)} {STREETS[g('sn', len(STREETS))]}")
    lines.append(f"Parcels: 1 | Weight {1 + g('w', 9)}.{1 + g('w2', 9)} kg | Warehouse bay {1 + g('wb', 30)}")
    return "\n".join(lines)


def render_prose(d):
    g = d["g"]
    m = lambda c: money(c, d["comma"])
    sym = d["sym"]
    if d["namefirst"]:
        s1 = (f"{d['name']} placed web order {d['onum']} on {d['odate']} and wants the confirmation sent to "
              f"{d['email']} once the parcel ships. ")
    else:
        s1 = (f"Web order {d['onum']} came in on {d['odate']} from {d['name']}; notices go to "
              f"{d['email']} please. ")
    phr = [f"{q} x {nm} at {sym}{m(p)} each" for nm, q, p in d["items"]]
    s2 = "The basket held " + "; ".join(phr) + ". "
    abbr = "The order total is" if g("tw", 2) == 0 else "Grand total for the basket is"
    s3 = f"{abbr} {sym}{m(d['total'])} in {d['ccue']} and the payment status is {d['scue']} per the gateway. "
    s4 = (f"It left the warehouse on {d['ship']} with {d['carrier']} under tracking number {d['trk']} and is "
          f"expected on {d['eta']} in {d['city']} by the carrier estimate; the parcel weighs "
          f"{1 + g('w', 9)}.{1 + g('w2', 9)} kg and the street number is {10 + g('st', 80)} "
          f"{STREETS[g('sn', len(STREETS))]} on the label.")
    return s1 + s2 + s3 + s4


def render_packet(d):
    g = d["g"]
    m = lambda c: money(c, d["comma"])
    sym = d["sym"] if g("usesym", 2) else ""
    qlab = ["qty", "quantity"][g("ql", 2)]
    docs = []
    head = "" if d["namefirst"] else "=== Order record ===\n"
    first_line = f"{d['name']} | account email {d['email']}\n" if d["namefirst"] else \
        f"Customer {d['name']} | account email {d['email']}\n"
    recA = head + first_line + f"Order ref {d['onum']} | order date {d['odate']} | channel web | locale {g('loc', 90) + 10}"
    plines = ["=== Packing slip ===", f"Order {d['onum']}"]
    for k, (nm, q, p) in enumerate(d["items"]):
        plines.append(f"  {sku(d, k)} {nm} | {qlab} {q} | unit {sym}{m(p)} | line {sym}{m(p * q)}")
    plines.append(f"  Order total {sym}{m(d['total'])}")
    recB = "\n".join(plines)
    recC = (f"=== Payment gateway notice ===\nBatch {1000 + g('bt', 8000)} | status: {d['scue']} | "
            f"settlement currency {d['ccue']}")
    recD = (f"=== Carrier label ===\nCarrier {d['carrier']} | tracking {d['trk']} | pickup {d['ship']} | "
            f"scheduled delivery {d['eta']} | destination {d['city']} | "
            f"{10 + g('st', 80)} {STREETS[g('sn', len(STREETS))]} | weight {1 + g('w', 9)}.{1 + g('w2', 9)} kg")
    rest = [recB, recC, recD]
    sh = g("perm", 3)
    rest = rest[sh:] + rest[:sh]
    if d["namefirst"]:
        docs = [recA] + rest
    else:
        docs = rest + [recA] if g("pa", 2) else [recA] + rest
    return "\n\n".join(docs)


def make(seed, i):
    d, facts = build(seed, i)
    layout = (i + seed) % 3
    text = [render_table, render_prose, render_packet][layout](d)
    suf = SUFFIXES[d["g"]("suf", len(SUFFIXES))]
    if suf:
        text = text + "\n\n" + suf
    return {"id": f"d-s{seed}-t144-{i:02d}", "sample_no": 144, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = make(a.seed, i)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += f"\nRef batch {i}"
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
