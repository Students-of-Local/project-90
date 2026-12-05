import argparse
import hashlib
import json
import sys

FAMILY = "s0981"
TASK_SAMPLE = 981

PROPERTIES = [
    "Harbor View Lot 4", "Cedar Mill Annex", "Riverside Yard 9", "Old Mill Parcel",
    "North Ridge Tract", "Eastgate Warehouse Pad", "Bayside Storage Lot", "Pine Hollow Site",
    "Summit Depot Plot", "Willow Creek Lot 2", "Grand Street Corner", "Lakeshore Annex B",
]
STATUS_CUES = {
    "complete": ["assessment complete", "completed", "final report issued"],
    "pending": ["assessment pending", "in progress", "awaiting"],
    "not_performed": ["not performed", "no assessment", "not conducted"],
}
REMED_CUES = {
    "yes": ["remediation required", "remediation is required", "cleanup required"],
    "no": ["no remediation", "remediation not required", "no cleanup"],
}
UNITS = ["ppm", "ppb", "mg/kg", "ug/L"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(x, n, seed):
    if x >= 1000 and h(seed, n, "comma") % 2 == 0:
        return f"{x:,}"
    if isinstance(x, float) and x != int(x):
        return f"{x}"
    return f"{int(x)}" if float(x).is_integer() else f"{x}"


def build(seed, n):
    name = PROPERTIES[h(seed, n, "name") % len(PROPERTIES)]
    parcel = f"PX-{100 + h(seed, n, 'pa') % 900}-{10 + h(seed, n, 'pb') % 89}"
    limit = float(10 + h(seed, n, "lim") % 40)
    # reading on both sides of limit, sometimes exactly at it
    mode = h(seed, n, "mode") % 5
    if mode == 0:
        reading = limit
    elif mode in (1, 2):
        reading = round(limit * (0.5 + (h(seed, n, 'r') % 45) / 100), 1)
    else:
        reading = round(limit * (1.05 + (h(seed, n, 'r2') % 80) / 100), 1)
    if reading == int(reading):
        reading = float(int(reading))
    unit = UNITS[h(seed, n, "unit") % len(UNITS)]
    status = ["complete", "pending", "not_performed"][h(seed, n, "st") % 3]
    remed = ["yes", "no"][h(seed, n, "rm") % 2]

    st_cue = STATUS_CUES[status][h(seed, n, "stc") % len(STATUS_CUES[status])]
    rm_cue = REMED_CUES[remed][h(seed, n, "rmc") % len(REMED_CUES[remed])]

    r_s = fmt_num(reading, n, seed)
    l_s = fmt_num(limit, n, seed)
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"{name} (parcel {parcel}). Environmental review: contaminant reading "
                f"{r_s} {unit} against a regulatory limit of {l_s} {unit}. "
                f"Assessment status: {st_cue}. Record note: {rm_cue}.")
    elif style == 1:
        text = (f"Site file, parcel {parcel}, property {name}.\n"
                f"Measured level: {r_s} {unit}\nRegulatory max/limit/ceiling: {l_s} {unit}\n"
                f"Status: {st_cue}\nRemediation: {rm_cue}")
    else:
        text = (f"Review entry for {name}; parcel ID {parcel}. Sampled level {r_s} {unit}, "
                f"cap set at {l_s} {unit}. The assessment is {st_cue}, and {rm_cue}.")

    facts = {
        "property_name": name,
        "parcel_id": parcel,
        "contaminant_reading": reading,
        "regulatory_limit": limit,
        "unit": unit,
        "assessment_status": status,
        "remediation_required": remed,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
