import argparse
import hashlib
import json
import sys

SITES = [
    ("Left Breast", "Left Lung"),
    ("Right Breast", "Right Lung"),
    ("Nasal Cavity", "Left Eye"),
    ("Prostate", "Rectum"),
    ("Larynx", "Spinal Cord"),
    ("Pelvis", "Bladder"),
]
ENERGIES = [6, 10, 15, 18]
WEDGES = [0, 15, 30, 45, 60]


def pick(seed, n, k, options):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return options[h[0] % len(options)]


def intval(seed, n, k, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return lo + (int.from_bytes(h[:4], "big") % (hi - lo + 1))


def fmt_num(v, commas):
    if commas and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    site, organ = pick(seed, n, "site", SITES)
    dose = intval(seed, n, "dose", 20, 70) * 100
    fractions = intval(seed, n, "fx", 1, 35)
    energy = pick(seed, n, "en", ENERGIES)
    width = intval(seed, n, "w", 5, 30)
    limit = intval(seed, n, "lim", 5, 30) * 100
    irregular = pick(seed, n, "irr", ["yes", "no"])
    wedge = pick(seed, n, "wedge", WEDGES)
    commas = (n % 2 == 0)
    layout = n % 3
    abbrev = (n % 4 == 0)

    dose_s = fmt_num(dose, commas)
    limit_s = fmt_num(limit, commas)
    surf_phrase = {
        "yes": pick(seed, n, "sy", ["irregular surface", "contour irregular", "uneven surface"]),
        "no": pick(seed, n, "sn", ["flat surface", "regular surface", "contour regular"]),
    }[irregular]
    fx_word = "Fx" if abbrev else "fractions"
    wedge_line = f"requested wedge {wedge} degrees" if wedge else "no wedge requested (0 degrees)"

    if layout == 0:
        text = (
            f"Treatment plan register\n"
            f"Site | Dose cGy | {fx_word} | Energy MV | Field cm | OAR | OAR limit cGy | Surface | Wedge\n"
            f"{site} | {dose_s} | {fractions} | {energy} | {width} | {organ} | {limit_s} | {surf_phrase} | {wedge_line}"
        )
    elif layout == 1:
        text = (
            f"Plan summary for {site}. The prescribed total is {dose_s} cGy delivered in {fractions} {fx_word}, "
            f"using a {energy} MV beam with a {width} cm field width. The nearby organ at risk is {organ}, "
            f"which must stay under {limit_s} cGy. The entrance has a {surf_phrase}, and {wedge_line}."
        )
    else:
        text = (
            f"Packet item 1: order header for {site}.\n"
            f"Packet item 2: dose {dose_s} cGy over {fractions} {fx_word}; beam {energy} MV; field {width} cm.\n"
            f"Packet item 3: organ at risk {organ}, dose limit {limit_s} cGy.\n"
            f"Packet item 4: {surf_phrase}; {wedge_line}."
        )

    facts = {
        "treatment_site": site,
        "prescribed_dose_cgy": dose,
        "fractions": fractions,
        "beam_energy_mv": energy,
        "field_width_cm": width,
        "sensitive_organ": organ,
        "organ_dose_limit_cgy": limit,
        "surface_contour_irregular": irregular,
        "wedge_angle_deg": wedge,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t839-{n:02d}",
            "sample_no": 839,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
