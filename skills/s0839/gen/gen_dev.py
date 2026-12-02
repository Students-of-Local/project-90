import argparse
import hashlib
import json
import sys

FAMILY = "s0839"

DEVICES = [
    ("compensator", "compensator"),
    ("shield", "shield"),
    ("wedge", "wedge filter"),
]

STYLES = ["compensator", "shielding", "shield", "wedge", "wedge filter"]


def h(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seed, n, tag, options):
    return options[h(seed, n, tag) % len(options)]


def num(seed, n, tag, lo, hi, step=1):
    count = (hi - lo) // step + 1
    return lo + step * (h(seed, n, tag) % count)


def fmt_int(v, commas):
    if commas and v >= 1000:
        return f"{v:,}"
    return str(v)


def build_row(seed, n):
    dev_key, dev_word = pick(seed, n, "dev", DEVICES)
    plan_id = f"PL-{num(seed, n, 'pid', 1000, 9999)}"
    energy = pick(seed, n, "en", [6, 6, 10, 15, 18])
    target = num(seed, n, "tg", 40, 80, 2)
    organ = num(seed, n, "og", 20, 60, 1)
    width = num(seed, n, "w", 4, 20)
    length = num(seed, n, "l", 4, 25)
    slope = num(seed, n, "sl", 5, 40, 5)
    depth = num(seed, n, "dp", 3, 15)
    wedge = pick(seed, n, "wg", [15, 30, 45, 60])
    shield = num(seed, n, "sh", 2, 10)
    commas = h(seed, n, "cm") % 2 == 0
    lead_name = h(seed, n, "lead") % 2 == 0
    style = pick(seed, n, "sty", STYLES)
    if dev_key == "compensator":
        style = "compensator"
    elif dev_key == "shield":
        style = pick(seed, n, "sty2", ["shield", "shielding"])
    else:
        style = pick(seed, n, "sty3", ["wedge", "wedge filter"])

    body = (
        f"Treatment plan {plan_id}. Beam energy {energy} MV photons. "
        f"Prescribed target dose {target} Gy; critical organ dose limit {organ} Gy. "
        f"Field {width} cm wide by {length} cm long. "
        f"Surface slope across the field {slope} degrees. "
        f"Target depth {depth} cm. "
        f"Available wedge angle {wedge} degrees. "
        f"Available shield thickness {shield} cm. "
        f"Requested device: {style}."
    )
    if commas:
        body = body.replace(f"{target} Gy", f"{target} Gy")
    if lead_name:
        text = f"{plan_id} plan summary. " + body[len(f"Treatment plan {plan_id}. "):]
    else:
        text = body + f" Plan reference {plan_id}."

    facts = {
        "plan_id": plan_id,
        "beam_energy_mv": float(energy),
        "target_dose_gy": float(target),
        "max_organ_dose_gy": float(organ),
        "field_width_cm": float(width),
        "field_length_cm": float(length),
        "surface_slope_deg": float(slope),
        "tissue_depth_cm": float(depth),
        "wedge_available_deg": float(wedge),
        "shield_thickness_cm": float(shield),
        "device_type": dev_key,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    sample_no = 839
    for n in range(args.per_task):
        text, facts = build_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{sample_no}-{n:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
