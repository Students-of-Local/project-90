import argparse
import hashlib
import json
import sys

CLIENTS = ["Harbor Supply Co", "Mariposa Homes LLC", "Ellis Family Trust", "Northgate Properties", "Rivera & Sons Builders", "Oakfield School District", "Dana Whitcomb", "Pine Hollow HOA", "Cedar Ridge Dental", "Vance Holdings"]
JOBS = ["Deck Rebuild", "Kitchen Cabinet Install", "Porch Repair", "Attic Framing", "Stair Replacement", "Shed Construction", "Window Trim Refresh", "Garage Loft Build", "Fence Panel Replacement", "Bathroom Vanity Frame"]
ITEMS = ["Pressure-treated 2x6 lumber", "Deck screws box", "Plywood sheet 3/4in", "Hinge set", "Joist hanger", "Drywall sheet 4x8", "Construction adhesive tube", "Cedar fence picket", "Galvanized nails 16d lb", "Door casing trim 8ft", "Threaded rod 3/8in", "Insulation batt roll"]


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def pick(seq, key, n):
    return seq[int(h(key)[:8], 16) % len(seq)]


def num(key, lo, hi):
    return lo + int(h(key)[:10], 16) % (hi - lo + 1)


def money(v):
    return f"{v:,}" if v >= 1000 else str(v)


def build(seed, n):
    key = f"{seed}-{n}"
    client = pick(CLIENTS, key + "c", 0)
    job = pick(JOBS, key + "j", 0)
    k = 2 + num(key + "k", 0, 3)
    materials = []
    for i in range(k):
        item = pick(ITEMS, key + f"i{i}", 0)
        qty = num(key + f"q{i}", 1, 60)
        price = num(key + f"p{i}", 300, 4000) / 100.0
        materials.append({"item": item, "quantity": qty, "unit_price": price})
    labor_hours = num(key + "lh", 40, 2400) / 10.0
    labor_rate = num(key + "lr", 3500, 8500) / 100.0
    markup = num(key + "mk", 50, 250) / 10.0
    if markup == int(markup):
        markup = int(markup)

    lines = []
    style = n % 3
    if style == 0:
        lines.append(f"Estimate for {client} - job: {job}")
        for m in materials:
            lines.append(f"  {m['item']}: qty {m['quantity']} @ ${m['unit_price']:.2f} each")
        lines.append(f"Labor: {labor_hours} hrs at ${labor_rate:.2f}/hr")
        lines.append(f"Markup on materials: {markup}%")
    elif style == 1:
        mats = "; ".join(f"{m['quantity']} x {m['item']} at {m['unit_price']:.2f}" for m in materials)
        lines.append(f"Client {client} asked us to quote the {job} project. Materials: {mats}. Crew labor runs {labor_hours} hours billed at {labor_rate:.2f} an hour, and our standard markup of {markup} percent applies to materials.")
    else:
        lines.append(f"Packet: quote sheet for {job}")
        lines.append(f"Customer: {client}")
        for m in materials:
            lines.append(f"Line | {m['item']} | qty {m['quantity']} | unit {money(int(m['unit_price'])) if m['unit_price'] >= 1000 else m['unit_price']:} ")
        lines.append(f"Labour hours {labor_hours}; rate {labor_rate:.2f}/h")
        lines.append(f"Markup {markup}% on materials only")
    text = "\n".join(lines)

    facts = {
        "client": client,
        "job_name": job,
        "materials": materials,
        "labor_hours": labor_hours,
        "labor_rate": labor_rate,
        "markup_percent": markup,
    }
    return {"id": f"d-s{seed}-t1305-{n:02d}", "sample_no": 1305, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
