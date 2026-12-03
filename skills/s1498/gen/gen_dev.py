import argparse
import hashlib
import json
import sys

VEHICLES = ["TRL", "CNT", "FLT", "VAN", "RIG"]
CARGOS = [
    "Steel coil bundle", "Palletized engine parts", "Timber stack", "Precast concrete slab",
    "Machine tool crate", "Paper reel set", "Packaged glass panels", "Boxed electronics",
]
METHODS = ["strapping", "chaining", "blocking", "combined"]
CUES = {
    "strapping": ["strap", "strapping", "lashing strap"],
    "chaining": ["chain", "chaining"],
    "blocking": ["block", "blocking", "dunnage"],
    "combined": ["combined", "combination", "mixed"],
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def fmt_num(n, commas):
    return f"{n:,}" if commas else str(n)


def make_row(seed, sample_no, idx, task_index):
    key = f"{seed}-{sample_no}-{idx}"
    v = h(key)
    vehicle = f"{VEHICLES[v % len(VEHICLES)]}-{100 + (v // 7) % 900}"
    cargo = CARGOS[(v // 13) % len(CARGOS)]
    max_cap = 15000 + ((v // 31) % 30) * 500
    # alternate over/under capacity
    over = (v // 97) % 3 == 0
    weight = max_cap + ((v // 101) % 40 + 1) * 100 if over else max_cap - ((v // 101) % 40 + 5) * 100
    req_pts = 4 + (v // 151) % 6
    short = (v // 199) % 3 == 0
    pts = req_pts - (1 + (v // 211) % 2) if short else req_pts
    min_sf = round(0.70 + ((v // 223) % 10) * 0.01, 2)
    ok_stab = (v // 227) % 2 == 0
    sf = round(min_sf + ((v // 229) % 15) * 0.01 + 0.01, 2) if ok_stab else round(min_sf - ((v // 229) % 10) * 0.01 - 0.01, 2)
    if sf < 0.05:
        sf = 0.05
    method = METHODS[(v // 233) % len(METHODS)]
    cue = CUES[method][(v // 239) % len(CUES[method])]
    commas = (v // 241) % 2 == 0
    abbrev = (v // 251) % 2 == 0
    cargo_first = (v // 257) % 2 == 0

    wt = fmt_num(weight, commas)
    cap = fmt_num(max_cap, commas)
    if abbrev:
        loading = f"Loading plan: vehicle {vehicle}, cargo \"{cargo}\", gross load {wt} kg."
        cap_line = f"Capacity table: max load capacity {cap} kg for {vehicle}."
    else:
        loading = f"Loading plan for vehicle {vehicle}: item \"{cargo}\" totals {wt} kilograms."
        cap_line = f"Load capacity: the vehicle {vehicle} is rated at a maximum of {cap} kilograms."
    if cargo_first:
        header = f"Cargo {cargo} is loaded on {vehicle}."
    else:
        header = f"Document for {vehicle}."
    sec = (
        f"Securing specification: {pts} securing points provided, {req_pts} securing points required. "
        f"Primary method: {cue} securing."
    )
    stab = (
        f"Stability summary: stability factor {sf} against a minimum of {min_sf} for this configuration."
    )
    text = "\n".join([header, loading, cap_line, sec, stab])

    facts = {
        "vehicle_id": vehicle,
        "cargo_name": cargo,
        "cargo_weight_kg": weight,
        "max_capacity_kg": max_cap,
        "securing_points": pts,
        "required_securing_points": req_pts,
        "stability_factor": sf,
        "min_stability_factor": min_sf,
        "securing_method": method,
    }
    return {
        "id": f"d-s{seed}-t1498-{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_nos = [1498]
    out = []
    for sn in sample_nos:
        for i in range(args.per_task):
            out.append(make_row(args.seed, sn, i, 0))
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
