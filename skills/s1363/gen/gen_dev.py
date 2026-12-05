import argparse
import hashlib
import json

FAMILY = "s1363"

MACHINES = ["RB-7", "BK-3", "DR-12", "RB-2", "BK-9", "DR-4", "RB-11", "BK-5"]
PRODUCTS = {
    "roasted": ["Harbor Blend Coffee", "Dark Espresso Beans", "Cocoa Nibs", "Sesame Seeds", "Hazelnut Kernels"],
    "baked": ["Sourdough Loaf", "Rye Crispbread", "Almond Biscuit", "Oat Cracker", "Milk Roll"],
    "dried": ["Apple Slices", "Mango Strips", "Chili Flakes", "Banana Chips", "Tomato Halves"],
}
CUES = {
    "roasted": ["roast", "roasting"],
    "baked": ["bake", "baking"],
    "dried": ["dry", "drying", "dehydrate"],
}
TYPES = ["roasted", "baked", "dried"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def num(seed, n, salt, lo, hi):
    return lo + h(seed, n, salt) % (hi - lo + 1)


def fmt_int(v, n):
    return f"{v:,}" if n % 2 == 0 and v >= 1000 else str(v)


def make_row(seed, n, sample_no):
    ptype = TYPES[h(seed, n, "type") % 3]
    product = pick(PRODUCTS[ptype], seed, n, "prod")
    machine = pick(MACHINES, seed, n, "mach")
    weight_g = num(seed, n, "w", 12, 480) * 100
    weight = round(weight_g / 100, 1)
    units = num(seed, n, "u", 4, 3200)
    minutes = num(seed, n, "m", 6, 240)
    temp = float(num(seed, n, "t", 90, 260))
    cue = pick(CUES[ptype], seed, n, "cue")
    style = h(seed, n, "style") % 3
    wfmt = f"{weight:.1f}" if n % 3 else f"{weight:.2f}"
    ufmt = fmt_int(units, n)
    if style == 0:
        text = (f"Batch log, line {machine}. Product: {product}. Process: {cue}. "
                f"Net weight {wfmt} kg. Units processed {ufmt}. "
                f"Run time {minutes} min. Set temperature {int(temp)} C.")
    elif style == 1:
        text = (f"Machine {machine} shift record\n"
                f"| Item | Value |\n"
                f"| product | {product} |\n"
                f"| operation | {cue} |\n"
                f"| qty | {ufmt} units |\n"
                f"| weight | {wfmt} kg net |\n"
                f"| cycle | {minutes} minutes |\n"
                f"| setpoint | {int(temp)} degrees C |")
    else:
        text = (f"Packet, {machine}.\nWork note: we ran {product} on {cue} duty. "
                f"Total {ufmt} units went through, {wfmt} kg net, over {minutes} minutes. "
                f"Temperature held at {int(temp)} C.")
    facts = {
        "machine_id": machine,
        "product_type": ptype,
        "product_name": product,
        "weight_kg": weight,
        "amount_processed_units": units,
        "processing_minutes": minutes,
        "temperature_c": temp,
    }
    return {
        "id": f"d-s{seed}-t{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n, 1363)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
