import argparse
import hashlib
import json

FAMILY = "s0180"
SAMPLE_NO = 180
TASK_TAG = "t180"


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seed, n, options, salt=""):
    return options[h(seed, n, salt) % len(options)]


PLANTS = ["Riverside Plant", "Northgate Facility", "Eastfield Works", "Lakeside Site", "Harbor Unit"]
PRODUCTS = ["infusion pump", "valve assembly", "sensor module", "filter cartridge", "control board"]
MONTHS = ["March", "June", "September", "December", "April", "October"]


def fmt_num(n, style):
    if style % 2 == 0 and n >= 1000:
        return f"{n:,}"
    return str(n)


def build(seed, n):
    plant = pick(seed, n, PLANTS, "plant")
    product = pick(seed, n, PRODUCTS, "prod")
    month = pick(seed, n, MONTHS, "mon")
    style = h(seed, n, "style")

    units = 4000 + h(seed, n, "u") % 30000
    complaints = h(seed, n, "c") % 40
    insp_total = 20 + h(seed, n, "it") % 60
    insp_on = max(0, insp_total - h(seed, n, "io") % 12)
    deviations = h(seed, n, "d") % 6
    comp_target = pick(seed, n, [1.0, 1.5, 2.0, 2.5, 3.0], "ct")
    ontime_target = pick(seed, n, [90.0, 92.0, 95.0, 97.0], "ot")
    dev_target = 1 + h(seed, n, "dt") % 4

    facts = {
        "units_shipped": units,
        "complaints": complaints,
        "inspections_total": insp_total,
        "inspections_on_time": insp_on,
        "deviations": deviations,
        "complaint_target_per_1000": comp_target,
        "on_time_target_percent": ontime_target,
        "deviation_target": dev_target,
    }

    u = fmt_num(units, style)
    lines = [
        f"Quality tracking register - {plant}, {month} period. Product line: {product}.",
        f"Shipments log: total units shipped {u} for the period.",
        f"Customer complaint log: {complaints} complaints recorded against the shipped lot.",
        f"Inspection schedule: {insp_total} inspections scheduled; {insp_on} completed on or before due date.",
        f"Deviation tracker: {deviations} quality deviations currently open.",
        f"Targets: complaints not to exceed {comp_target} per 1000 units; on-time inspections at least {ontime_target}%; open deviations maximum {dev_target}.",
    ]
    if style % 3 == 0:
        lines.insert(0, "Please compute the quality metrics from this register.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        text, facts = build(args.seed, i)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-{TASK_TAG}-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
