import argparse
import hashlib
import json
import sys

PERIODS = ["Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026", "March 2026", "April 2026", "H1 2026", "Week 14 2026"]
PM_LABELS = ["Quarterly inverter inspection", "Gearbox oil sampling", "Blade inspection", "Yaw system lubrication", "Tower bolt torque check", "Brake pad check", "Anemometer calibration"]
REP_LABELS = ["Pitch motor replacement", "Generator bearing repair", "Converter fault reset", "Hydraulic leak repair", "Blade crack patch", "Sensor replacement", "Gearbox seal repair"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, commas):
    if commas and v >= 1000:
        return f"${v:,}"
    return f"${v}"


def build(seed, n):
    k = h(seed, n, 0)
    period = PERIODS[k % len(PERIODS)]
    commas = (h(seed, n, 1) % 2) == 0
    n_pm = 1 + h(seed, n, 2) % 3
    n_rep = 1 + h(seed, n, 3) % 3
    pm = []
    for i in range(n_pm):
        hrs = 1 + h(seed, n, 10 + i) % 12
        rate = 60 + h(seed, n, 20 + i) % 60
        parts = 50 + h(seed, n, 30 + i) % 900
        pm.append({"hours": hrs, "hourly_rate": rate, "parts_cost": parts})
    reps = []
    for i in range(n_rep):
        hrs = 2 + h(seed, n, 40 + i) % 30
        rate = 70 + h(seed, n, 50 + i) % 70
        parts = 100 + h(seed, n, 60 + i) % 9000
        reps.append({"hours": hrs, "hourly_rate": rate, "parts_cost": parts})
    lines = []
    if h(seed, n, 4) % 2 == 0:
        lines.append(f"Wind farm maintenance log, {period}")
    else:
        lines.append(f"WF maintenance report - period: {period}")
    for i, t in enumerate(pm):
        lab = PM_LABELS[h(seed, n, 70 + i) % len(PM_LABELS)]
        lines.append(f"PM {lab}: {t['hours']} h at ${t['hourly_rate']}/h labor, parts {fmt_money(t['parts_cost'], commas)}")
    for i, r in enumerate(reps):
        lab = REP_LABELS[h(seed, n, 80 + i) % len(REP_LABELS)]
        lines.append(f"Corrective: {lab} - labor {r['hours']} hours @ {fmt_money(r['hourly_rate'], False)} per hour; parts {fmt_money(r['parts_cost'], commas)}")
    text = "\n".join(lines) + "\nPlease estimate the total cost of repairs and preventive maintenance for this period."
    facts = {"period": period, "pm_tasks": pm, "repairs": reps}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    sample_no = 71
    n = 0
    while len(out) < a.per_task:
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        n += 1
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t773-{len(out):02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        out.append(row)
    for r in out:
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
