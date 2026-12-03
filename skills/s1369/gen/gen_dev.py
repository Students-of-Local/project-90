import argparse
import hashlib
import json
import sys

FAMILY = "s1369"
SAMPLE_NO = 1369

MATERIALS = ["Harbor Steel 4130", "Ridge Alloy 6061", "Kestrel Stainless 304", "Marlow Copper C110", "Tern Brass 260", "Alder Mild Steel A36"]
PLACES = ["Plant 3", "Dock 7", "Line B", "Cell 12", "Bay North", "Annex 2"]
PROCESSES = [
    ("welding", ["weld", "welding", "MIG", "TIG"]),
    ("soldering", ["solder", "soldering"]),
    ("brazing", ["braze", "brazing"]),
]
STATUSES = [
    ("on_schedule", ["on schedule", "on track"]),
    ("behind_schedule", ["behind schedule", "late"]),
    ("ahead_of_schedule", ["ahead of schedule", "early"]),
]
STATUS_PHRASE_OK = {
    "on_schedule": ["on schedule", "on track"],
    "behind_schedule": ["behind schedule", "late"],
    "ahead_of_schedule": ["ahead of schedule", "early"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seed, n, salt, options):
    return options[h(seed, n, salt) % len(options)]


def fmt_int(value, seed, n):
    if h(seed, n, "comma") % 2 == 0 and value >= 1000:
        return f"{value:,}"
    return str(value)


def build(seed, n):
    proc_name, proc_cues = pick(seed, n, "proc", PROCESSES)
    status_name, status_cues = pick(seed, n, "status", STATUSES)
    material = pick(seed, n, "mat", MATERIALS)
    place = pick(seed, n, "place", PLACES)
    job_num = 40000 + (h(seed, n, "job") % 9000)
    job_id = f"WO-{job_num}"
    length_tenths = 100 + (h(seed, n, "len") % 4000)
    length = length_tenths / 10.0
    tol_hund = 5 + (h(seed, n, "tol") % 40)
    tol = tol_hund / 100.0
    qty = 10 + (h(seed, n, "qty") % 990)
    month = 1 + (h(seed, n, "mon") % 12)
    day = 1 + (h(seed, n, "day") % 28)
    year = 2026
    due = f"{year}-{month:02d}-{day:02d}"
    due_words = f"{year:04d}-{month:02d}-{day:02d}"
    proc_cue = pick(seed, n, "pcue", proc_cues)
    status_cue = pick(seed, n, "scue", status_cues)
    layout = h(seed, n, "layout") % 3
    qty_str = fmt_int(qty, seed, n)

    if layout == 0:
        text = (
            f"Work order {job_id} | Station {place}\n"
            f"Operation: {proc_cue} of the bracket assembly\n"
            f"Base material: {material}\n"
            f"Nominal part length: {length:.1f} mm (plus/minus {tol:.2f} mm)\n"
            f"Quantity ordered: {qty_str} pcs\n"
            f"Due date: {due}\n"
            f"Production schedule note: this job is {status_cue}."
        )
    elif layout == 1:
        text = (
            f"Hello team, please pick up {job_id} at {place}. We need {qty_str} pieces of the "
            f"{material} part, cut to {length:.1f} millimetres long with a tolerance of "
            f"{tol:.2f} millimetres either way. The {proc_cue} step is the main operation. "
            f"Ship by {due_words}. The schedule shows it {status_cue}."
        )
    else:
        text = (
            f"Packet memo A: job {job_id}, process {proc_cue}, at {place}.\n"
            f"Packet memo B: material {material}; length {length:.1f} mm; tol {tol:.2f} mm; "
            f"qty {qty_str}.\n"
            f"Packet memo C: due {due}; status {status_cue}."
        )

    facts = {
        "job_id": job_id,
        "process": proc_name,
        "base_material": material,
        "part_length_mm": length,
        "tolerance_mm": tol,
        "quantity": qty,
        "due_date": due,
        "schedule_status": status_name,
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
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
