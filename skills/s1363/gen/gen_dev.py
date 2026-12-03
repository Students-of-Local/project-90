import argparse
import hashlib
import json
import sys

MACHINES = ["Drum Roaster 2", "Tray Oven A", "Belt Dryer 3", "Rotary Roaster 1", "Deck Oven B", "Cabinet Dryer 4"]
PRODUCTS = {
    "roasted": ["Almond Batch", "Cocoa Nib Lot", "Hazelnut Run", "Coffee Green Mix"],
    "baked": ["Rye Loaf Tray", "Shortbread Batch", "Cracker Sheet", "Granola Slab"],
    "dried": ["Apple Slice Lot", "Chili Flake Run", "Mango Strip Batch", "Herb Leaf Lot"],
}
CUES = {
    "roasted": ["roast", "roasting"],
    "baked": ["bake", "baking"],
    "dried": ["dry", "drying"],
}
TYPES = ["roasted", "baked", "dried"]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h[:12], 16) % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return lo + int(h[:12], 16) % (hi - lo + 1)


def fmt_time(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def build(seed, n):
    ptype = TYPES[n % 3]
    machine = pick(seed, n, "m", MACHINES)
    product = pick(seed, n, "p", PRODUCTS[ptype])
    inw = round(num(seed, n, "iw", 400, 3000) / 10, 1)
    loss = num(seed, n, "loss", 40, 180) / 10
    outw = round(inw - loss, 1)
    units = num(seed, n, "u", 5, 60)
    start = num(seed, n, "st", 360, 1000)
    dur = num(seed, n, "d", 30, 240)
    end = start + dur
    temp = float(num(seed, n, "t", 90, 220))
    cue = pick(seed, n, "cue", CUES[ptype])
    style = n % 3
    iw_txt = f"{int(inw * 1000):,}" if False else f"{inw}"
    if style == 0:
        doc = (f"Processing log, {machine}.\n"
               f"Product: {product} ({cue} run)\n"
               f"Charge in: {iw_txt} kg; discharge out: {outw} kg\n"
               f"Units loaded: {units}\n"
               f"Cycle start {fmt_time(start)}, cycle end {fmt_time(end)}\n"
               f"Setpoint {temp} C")
    elif style == 1:
        doc = (f"On {machine} we ran {product} for a {cue} cycle. We put in {iw_txt} kg "
               f"and pulled {outw} kg out, {units} units total. The cycle began at "
               f"{fmt_time(start)} and finished at {fmt_time(end)} with the temperature held at "
               f"{temp} C.")
    else:
        doc = (f"Batch sheet\n| Machine | {machine} |\n| Item | {product} |\n"
               f"| Process | {cue} |\n| Input kg | {iw_txt} |\n| Output kg | {outw} |\n"
               f"| Units | {units} |\n| Start | {fmt_time(start)} |\n"
               f"| End | {fmt_time(end)} |\n| Temp C | {temp} |")
    facts = {"run": {
        "machine": machine, "product_name": product, "product_type": ptype,
        "input_weight_kg": inw, "output_weight_kg": outw, "units_processed": units,
        "start_time": fmt_time(start), "end_time": fmt_time(end),
        "setpoint_temp_c": temp,
    }}
    return doc, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        doc, facts = build(a.seed, n)
        key = " ".join(doc.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t1363-{n:02d}",
            "sample_no": 1363,
            "input": doc,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
