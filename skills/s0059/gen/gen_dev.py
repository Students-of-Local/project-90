import argparse
import hashlib
import json

AREAS = [
    "Riverbend District", "Harbor Zone", "North Mesa", "Cedar Flats",
    "Lower Basin", "Eastgate Quarter", "Pine Hollow", "Silver Creek Valley",
    "Westfield Annex", "Ridgeline Tract",
]

METRIC_CUES = {
    "use": ["water use", "usage"],
    "demand": ["demand"],
    "quality": ["quality", "turbidity", "contaminant"],
}
UNIT_CUES = {
    "mgd": ["mgd", "million gallons"],
    "mg/L": ["mg/L"],
    "NTU": ["NTU"],
}
METRIC_UNIT = {"use": "mgd", "demand": "mgd", "quality": None}

TEMPLATES = [
    "{area}: {metric_phrase} reading is {reading} {unit_phrase}; limit is {limit} {unit_phrase}.",
    "Monitoring note for {area}. Recorded {metric_phrase} at {reading} {unit_phrase} against a threshold of {limit} {unit_phrase}.",
    "Field log ({area}): the {metric_phrase} measured {reading} {unit_phrase}, threshold {limit} {unit_phrase}.",
    "Please review the {metric_phrase} figures for {area}. Current value {reading} {unit_phrase}, limit {limit} {unit_phrase}.",
    "{area} water data: {metric_phrase} = {reading} {unit_phrase} (limit {limit} {unit_phrase}).",
    "Summary for {area} -- {metric_phrase} came in at {reading} {unit_phrase}. The allowed limit is {limit} {unit_phrase}.",
]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def fmt_num(x):
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return ("%.2f" % x).rstrip("0").rstrip(".")


def make_row(seed, n, sample_no):
    k = h(f"{seed}-{n}")
    metrics = ["use", "demand", "quality"]
    metric = metrics[k % 3]
    if metric == "quality":
        unit = ["mg/L", "NTU"][(k // 3) % 2]
    else:
        unit = METRIC_UNIT[metric]
    area = AREAS[(k // 7) % len(AREAS)]
    if unit == "mgd":
        reading = round(0.5 + (h(f"r{seed}-{n}") % 900) / 100.0, 2)
        limit = round(0.5 + (h(f"l{seed}-{n}") % 900) / 100.0, 2)
    elif unit == "mg/L":
        reading = round(0.1 + (h(f"r{seed}-{n}") % 500) / 100.0, 2)
        limit = round(0.1 + (h(f"l{seed}-{n}") % 500) / 100.0, 2)
    else:
        reading = round(0.2 + (h(f"r{seed}-{n}") % 400) / 100.0, 2)
        limit = round(0.2 + (h(f"l{seed}-{n}") % 400) / 100.0, 2)
    if reading == limit:
        limit = round(limit + 0.5, 2)

    metric_phrase = METRIC_CUES[metric][(k // 11) % len(METRIC_CUES[metric])]
    unit_phrase = UNIT_CUES[unit][(k // 13) % len(UNIT_CUES[unit])]
    tmpl = TEMPLATES[(k // 17) % len(TEMPLATES)]
    text = tmpl.format(
        area=area,
        metric_phrase=metric_phrase,
        reading=fmt_num(reading),
        limit=fmt_num(limit),
        unit_phrase=unit_phrase,
    )
    facts = {
        "area": area,
        "metric": metric,
        "reading": float(reading),
        "unit": unit,
        "limit": float(limit),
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
        row = make_row(args.seed, n, 59)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
