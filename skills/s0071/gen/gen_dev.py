import argparse
import hashlib
import json
import sys

SITES = ["Cedar Ridge Wind Farm", "North Mesa Wind Project", "Harbor Point Wind Station", "Oak Flats Wind Park", "Silver Creek Wind Array", "Eastwind Ridge Project"]
CATS = ["preventive_maintenance", "repair", "operations"]
CUES = {
    "preventive_maintenance": ["preventive maintenance", "scheduled service", "planned inspection", "PM"],
    "repair": ["repair", "corrective", "unplanned fault"],
    "operations": ["operations", "site monitoring", "site support", "routine running cost"],
}
WO_PREFIX = "WO-"


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def fmt_money(v):
    if v >= 1000 and int(v) == v:
        return f"{int(v):,}"
    return str(v)


def build(seed, n, sample_no):
    site = SITES[h(seed, n, 0) % len(SITES)]
    rate = [85, 88.5, 92, 95, 97.5, 102][h(seed, n, 1) % 6]
    cont = [10, 12, 15, 18][h(seed, n, 2) % 4]
    count = 2 + h(seed, n, 3) % 3
    items = []
    for i in range(count):
        cat = CATS[(h(seed, n, 10 + i)) % 3]
        if i == 0 and cat != "repair" and count >= 3:
            cat = "repair"
        units = 1 + h(seed, n, 20 + i) % 9
        hours = [1.5, 2.25, 3.5, 4, 6, 9.5, 14, 40][h(seed, n, 30 + i) % 8]
        parts = [75, 140, 300, 600, 1850, 2300][h(seed, n, 40 + i) % 6]
        wo = f"{WO_PREFIX}{3100 + (h(seed, n, 50 + i) % 900)}"
        items.append({"work_order": wo, "category": cat, "units": units,
                      "hours_per_unit": hours, "parts_per_unit": parts})
    cue_idx = h(seed, n, 60) % 2
    lines = []
    lines.append(f"Wind farm: {site}")
    lines.append(f"Technician labor rate: ${fmt_money(rate)} per hour")
    lines.append(f"Repair contingency: {cont}% on base repair cost")
    lines.append("Work items:")
    for it in items:
        cue = CUES[it["category"]][cue_idx % len(CUES[it["category"]])]
        lines.append(f"- {it['work_order']} | {cue} | {it['units']} turbines | "
                     f"{it['hours_per_unit']} h each | parts ${fmt_money(it['parts_per_unit'])} each")
    text = "\n".join(lines)
    facts = {
        "site": site,
        "labor_rate_per_hour": rate,
        "repair_contingency_percent": cont,
        "items": items,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sample_no = 71
        text, facts = build(a.seed, n, sample_no)
        row = {"id": f"d-s{a.seed}-t773-{n:02d}", "sample_no": sample_no,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
