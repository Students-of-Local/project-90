import argparse
import hashlib
import json
import datetime

NAMES = ["Sodium Carbonate", "Glycerin Base", "Citric Acid", "Potassium Hydroxide", "Titanium Dioxide",
         "Propylene Glycol", "Calcium Chloride", "Xanthan Gum", "Isopropyl Alcohol", "Sodium Lauryl Sulfate",
         "Deionized Water", "Ammonium Nitrate", "Zinc Oxide", "Acetic Acid", "Sodium Silicate",
         "Ethylene Glycol", "Phosphoric Acid", "Magnesium Sulfate", "Methanol", "Toluene", "Latex Binder",
         "Surfactant Blend", "Silica Filler", "Sodium Bicarbonate", "Resin Solution", "Urea", "Kaolin",
         "Boric Acid", "Defoamer", "Caustic Soda"]
PRODUCTS = ["liquid detergent concentrate", "glycerin soap base", "acrylic coating", "fertilizer solution",
            "industrial cleaner", "antifreeze blend", "paint base", "water treatment powder",
            "adhesive emulsion", "descaler"]
PLANTS = ["Unit 4", "Plant 2", "Building C", "North Works", "Line 7", "Blending Hall", "Unit 12"]
PREFIX = ["B-", "BT-", "R-", "MB-", "CP-", "LOT-"]
UNITS = [("kg", "kilograms"), ("L", "liters"), ("lb", "pounds"), ("gal", "gallons")]
TARGETS = [120, 250, 480, 500, 750, 1000, 1250, 1800, 2400, 3600, 5000, 7500, 12000, 337.5, 862.5, 45, 80,
           640, 2000, 15000]
GRADES = ["tech", "USP", "food", "reagent", "std"]
INIT = ["RM", "TK", "JL", "AP", "DS", "MN"]


def H(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16)


def fmt(x, commas=False):
    s = ('%.3f' % x).rstrip('0').rstrip('.')
    if commas:
        ip, _, fp = s.partition('.')
        s = f"{int(ip):,}" + ('.' + fp if fp else '')
    return s


def num(x):
    x = round(x, 3)
    return int(x) if x == int(x) else x


def build(seed, n):
    g = lambda tag, m: H(seed, n, tag) % m
    layout = (n + seed) % 3
    commas = g("comma", 2) == 0
    abbr = g("abbr", 2) == 0
    idfirst = g("idfirst", 2) == 0
    u, uw = UNITS[g("unit", len(UNITS))]
    unit_txt = u if abbr else uw
    bid = PREFIX[g("pre", len(PREFIX))] + str(1000 + g("bnum", 9000))
    T = TARGETS[g("target", len(TARGETS))]
    k = 1 + g("k", 6)
    if n % 10 == 3:
        k = 1
    # distinct ingredient names
    start = g("nstart", len(NAMES))
    step = [1, 7, 11, 13][g("nstep", 4)]
    names, i = [], start
    while len(names) < k:
        nm = NAMES[i % len(NAMES)]
        if nm not in names:
            names.append(nm)
        i += step
        if step % len(NAMES) == 0:
            i += 1
    ings = []
    for j, nm in enumerate(names):
        q = (5 + H(seed, n, f"q{j}") % 300) / 100.0
        if H(seed, n, f"qd{j}") % 4 == 0:
            q = (5 + H(seed, n, f"qe{j}") % 900) / 1000.0
        q = round(q, 3)
        ings.append((nm, q))
    has_out = g("hasout", 10) < 7
    if has_out:
        f = (80 + g("fac", 24)) / 100.0
        M = round(T * f, 1)
        if T == int(T):
            M = float(round(T * f))
        if M <= 0:
            M = 1.0
    else:
        M = 0.0
    d0 = datetime.date(2024, 1, 1) + datetime.timedelta(days=g("date", 360))
    dfmt = g("dfmt", 3)
    date = [d0.isoformat(), d0.strftime("%d %b %Y"), d0.strftime("%m/%d/%y")][dfmt]
    plant = PLANTS[g("plant", len(PLANTS))]
    product = PRODUCTS[g("prod", len(PRODUCTS))]
    ini = INIT[g("ini", len(INIT))]
    Ts = fmt(T, commas)
    Ms = fmt(M, commas)
    idlab = ["Batch No.", "Batch", "Run ID", "Batch ref"][g("idlab", 4)]
    tlab = ["Target batch size", "Planned qty", "Scheduled charge", "Target output", "Batch size ordered"][g("tlab", 5)]
    qlab = ["Qty per unit", "qty/unit", "Usage per unit of product", "Rate per unit"][g("qlab", 4)]
    mlab = ["Measured output", "Actual output", "Packed-out quantity", "Finished product recorded"][g("mlab", 4)]
    rev = 1 + g("rev", 9)
    lines = []
    if layout == 0:
        if idfirst:
            lines.append(f"{bid} | {plant} reactor log | {date}")
        else:
            lines.append(f"{plant} reactor log, shift {['A','B','C'][g('shift',3)]}, {date}")
            lines.append(f"{idlab}: {bid}    Product: {product}    Reactor: R-{10 + g('rx', 20)}")
        if idfirst:
            lines.append(f"Product: {product}    Reactor: R-{10 + g('rx', 20)}    Operator: {ini}")
        else:
            lines.append(f"Operator: {ini}    Jacket setpoint: {60 + g('temp', 30)} C")
        lines.append(f"{tlab}: {Ts} {unit_txt}    Hold time: {1 + g('hold', 5)} h")
        lines.append("")
        lines.append(f"FORMULA rev {rev} (quantities are per 1 {u} of finished product)")
        opt = g("cols", 2)
        if opt == 0:
            lines.append(f"Seq | Ingredient | Grade | {qlab} ({u}) | Lot")
            for j, (nm, q) in enumerate(ings):
                lines.append(f"{j + 1} | {nm} | {GRADES[H(seed, n, f'gr{j}') % 5]} | {fmt(q)} | L{4000 + H(seed, n, f'lot{j}') % 5000}")
        else:
            lines.append(f"Ingredient | Lot | Tank | {qlab} ({u})")
            for j, (nm, q) in enumerate(ings):
                lines.append(f"{nm} | L{4000 + H(seed, n, f'lot{j}') % 5000} | T-{1 + H(seed, n, f'tk{j}') % 20} | {fmt(q)}")
        lines.append("")
        if has_out:
            lines.append(f"Drums filled: {2 + g('drums', 30)}    QC sample: pass    {mlab}: {Ms} {unit_txt}")
        else:
            lines.append(f"Drums filled: 0    QC sample: pending    {mlab}: 0 {unit_txt} (not yet recorded)")
    elif layout == 1:
        if idfirst:
            s = f"{bid} was charged at {plant} on {date}, with a target of {Ts} {unit_txt} of {product}."
        else:
            s = f"On {date} the {plant} crew ran batch {bid} for {product}; the work order set the {tlab.lower()} at {Ts} {unit_txt}."
        lines.append(s)
        items = [f"{fmt(q)} {unit_txt} of {nm} per unit of finished product" for nm, q in ings]
        lines.append(f"The master formula (rev {rev}) lists " + "; ".join(items) + ".")
        lines.append(f"Reactor temperature held at {60 + g('temp', 30)} C for {1 + g('hold', 5)} hours; operator {ini} signed the log.")
        if has_out:
            lines.append(f"At pack-out the scale showed {Ms} {unit_txt} of finished product ({mlab.lower()}).")
        else:
            lines.append(f"No finished-product quantity had been recorded when the log was closed (measured output 0 {unit_txt}).")
        s = " ".join(lines)
        lines = [s]
    else:
        wo = 20000 + g("wo", 70000)
        first = f"{bid} - WORK ORDER WO-{wo}" if idfirst else f"WORK ORDER WO-{wo}"
        d1 = [first]
        if not idfirst:
            d1.append(f"{idlab}: {bid}")
        d1.append(f"Product: {product}; site {plant}; priority {1 + g('prio', 3)}")
        d1.append(f"{tlab}: {Ts} {unit_txt}, due {date}")
        d1.append(f"Schedule on line {1 + g('line', 6)}; customer PO {100000 + g('po', 800000)}.")
        d2 = [f"FORMULA SHEET rev {rev} - amounts per 1 {u} of product ({qlab})"]
        for nm, q in ings:
            d2.append(f"- {nm}: {fmt(q)} {u}/unit")
        d2.append(f"Approved by {ini}, effective {date}.")
        d3 = ["PACK-OUT SLIP"]
        if has_out:
            d3.append(f"Batch ref {bid}; drums filled {2 + g('drums', 30)}; QC pass.")
            d3.append(f"{mlab}: {Ms} {unit_txt}.")
        else:
            d3.append(f"Batch ref {bid}; slip not yet issued, drums filled 0.")
            d3.append(f"{mlab}: 0 {unit_txt} (none recorded).")
        docs = [d1, d2, d3]
        if g("order", 2) == 1 and not idfirst:
            docs = [d1, d3, d2]
        for dd in docs:
            lines.extend(dd)
            lines.append("")
        while lines and lines[-1] == "":
            lines.pop()
    text = "\n".join(lines)
    facts = {
        "batch_id": bid,
        "target_units": num(T),
        "ingredients": [{"name": nm, "quantity_per_unit": num(q)} for nm, q in ings],
        "measured_output": num(M),
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nPage {n + 1}"
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t1378-{n:02d}", "sample_no": 1378, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
