import argparse
import hashlib
import json
import sys

FAMILY = "s0350"
SAMPLE_NO = 350
SITES = ["Harbor Supply Co", "Northfield Clinic", "Pinecrest Logistics", "Ridgeway Credit Union", "Bayview Dental Group", "Summit Freight", "Lakeside Library", "Orchard Foods"]
MONTHS = ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]


def pick(seed, n, k):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(h[:12], 16)


def fmt_int(v, style):
    return f"{v:,}" if style % 2 == 0 and v >= 1000 else str(v)


def make_row(seed, n):
    r = lambda k, m: pick(seed, n, k) % m
    site = SITES[r(1, len(SITES))]
    month = MONTHS[r(2, len(MONTHS))]
    devices = 20 + r(3, 180)
    hours = [672, 720, 744][r(4, 3)]
    target = [99.0, 99.5, 99.9][r(5, 3)]
    down = round(r(6, 900) / 10.0, 1)
    incidents = r(7, 12)
    cap = [500, 1000, 2000, 10000][r(8, 4)]
    peak = round(cap * (0.2 + (r(9, 75) / 100.0)), 1)
    style = r(10, 4)
    layout = r(11, 3)
    name_first = r(12, 2) == 0

    facts = {
        "site": site,
        "month": month,
        "devices_total": devices,
        "devices_down_hours": down,
        "uptime_target": target,
        "incidents": incidents,
        "hours_in_month": hours,
        "bandwidth_peak_mbps": peak,
        "bandwidth_capacity_mbps": float(cap),
    }

    pk = fmt_int(int(peak) if peak == int(peak) else peak, style)
    cp = fmt_int(cap, style)
    tgt = f"{target}%"
    if layout == 0:
        body = (
            f"Network log summary for {site}, period {month}.\n"
            f"| Item | Value |\n"
            f"| Devices monitored | {devices} |\n"
            f"| Device-hours down | {down} |\n"
            f"| Contracted availability target | {tgt} |\n"
            f"| Incidents logged | {incidents} |\n"
            f"| Hours in month | {hours} |\n"
            f"| Peak bandwidth (Mbps) | {pk} |\n"
            f"| Provisioned capacity (Mbps) | {cp} |"
        )
    elif layout == 1:
        body = (
            f"Monthly NOC note for {site}. During {month} the team monitored {devices} devices "
            f"and logged {down} device-hours of outage across {incidents} incidents. "
            f"The SLA target is {tgt} across {hours} hours. Peak traffic hit {pk} Mbps on a "
            f"{cp} Mbps link."
        )
    else:
        body = (
            f"Packet for {site} ({month}).\nDoc 1: device roster shows {devices} devices.\n"
            f"Doc 2: outage ledger totals {down} device-hours; {incidents} incidents opened.\n"
            f"Doc 3: contract says uptime target {tgt}; calendar gives {hours} hours.\n"
            f"Doc 4: bandwidth peak {pk} Mbps against capacity {cp} Mbps."
        )
    if name_first:
        text = f"{site}\n{body}"
    else:
        text = body

    row_id = f"d-s{seed}-t{SAMPLE_NO}-{n:02d}"
    return {"id": row_id, "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(make_row(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
