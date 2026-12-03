#!/usr/bin/env python3
# Dev case generator for family s0772 (pharmacy patient profile maintenance).
import argparse
import hashlib
import json
import sys

FAMILY = "s0772"
TASK_ID = "1946"

NAMES = [
    "Marta Quillon", "Dev Anand Rao", "Ilse Varga", "Tomas Okonkwo", "Priya Desai",
    "Gunnar Helm", "Lucia Ferrante", "Samir Haddad", "Ruth Abebe", "Hector Mendel",
]
DRUGS = [
    ("Lisinopril", "10 mg"), ("Metformin", "500 mg"), ("Atorvastatin", "20 mg"),
    ("Amlodipine", "5 mg"), ("Sertraline", "50 mg"), ("Levothyroxine", "50 mcg"),
    ("Albuterol", "90 mcg"), ("Omeprazole", "20 mg"), ("Losartan", "25 mg"),
    ("Gabapentin", "300 mg"), ("Sulfamethoxazole", "800 mg"), ("Warfarin", "5 mg"),
]
ORDER_TYPES = ["new_rx", "refill", "dose_change", "discontinue"]
CUES = {
    "profile_on_file": {"yes": ["existing profile on file", "returning patient"],
                        "no": ["no profile on file", "new patient registration"]},
    "order_type": {"new_rx": ["new prescription", "new Rx"],
                   "refill": ["refill", "refill request"],
                   "dose_change": ["dose change", "strength change"],
                   "discontinue": ["discontinue", "stop order"]},
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    name = pick(NAMES, seed, n, "name")
    pid = f"PT-{10000 + h(seed, n, 'id') % 89999}"
    on_file = "yes" if h(seed, n, "file") % 2 == 0 else "no"
    date = f"2025-{1 + h(seed, n, 'm') % 12:02d}-{1 + h(seed, n, 'd') % 28:02d}"
    # profile list
    k = 0 if on_file == "no" else 2 + h(seed, n, "pk") % 3
    pool = DRUGS[:]
    start = h(seed, n, "ps") % len(pool)
    pool = pool[start:] + pool[:start]
    profile = [{"drug": d, "strength": s} for d, s in pool[:k]]
    # allergies
    allergies = []
    if h(seed, n, "al") % 3 == 0:
        allergies = [pick([d for d, _ in DRUGS], seed, n, "alg")]
    # orders: mix of profile drugs and new drugs, unique
    orders = []
    used = set()
    no = 1 + h(seed, n, "no") % 4
    for i in range(no):
        if profile and i % 2 == 0:
            d, s = profile[i % len(profile)]["drug"], profile[i % len(profile)]["strength"]
        else:
            d, s = pool[(i + 5) % len(pool)]
        if d in used:
            continue
        used.add(d)
        ot = ORDER_TYPES[h(seed, n, f"ot{i}") % 4]
        if ot in ("refill", "discontinue") and d not in [p["drug"] for p in profile]:
            ot = "new_rx"
        orders.append({"drug": d, "strength": s, "order_type": ot})
    facts = {
        "patient_name": name,
        "patient_id": pid,
        "profile_on_file": on_file,
        "update_date": date,
        "allergies": allergies,
        "profile_list": profile,
        "new_orders": orders,
    }
    return facts


def render(f, seed, n):
    lines = []
    comma = (h(seed, n, "c") % 2 == 0)
    lines.append(f"Patient profile sheet for {f['patient_name']} (ID {f['patient_id']}).")
    cue = CUES["profile_on_file"][f["profile_on_file"]]
    lines.append(f"Status: {cue[h(seed, n, 'cue') % len(cue)]}. Update date {f['update_date']}.")
    if f["allergies"]:
        lines.append("Reported allergies: " + ", ".join(f["allergies"]) + ".")
    else:
        lines.append("Reported allergies: none.")
    if f["profile_list"]:
        lines.append("Current medication list:")
        for p in f["profile_list"]:
            lines.append(f"  - {p['drug']} {p['strength']}")
    else:
        lines.append("Current medication list: none on file.")
    lines.append("Incoming orders:")
    for o in f["new_orders"]:
        oc = CUES["order_type"][o["order_type"]]
        lines.append(f"  * {o['drug']} {o['strength']} - {oc[h(seed, n, o['drug']) % len(oc)]}")
    text = "\n".join(lines)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        f = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t773-{n:02d}",
            "sample_no": 772,
            "input": render(f, a.seed, n),
            "facts": f,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
