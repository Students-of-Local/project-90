import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0369"
SAMPLE_NO = 369
TASK_ID = "21766"

ORGS = ["Harbor Supply Co", "Northfield Logistics LLC", "Brightwater Health", "Cedar Ridge Credit Union", "Pinecrest Media Group", "Summit Tooling Inc", "Lakeside Dental Partners", "Ironbridge Freight"]
PERIODS = ["Q1 2025", "Q2 2025", "Q3 2025", "Q4 2025", "H1 2025", "H2 2025"]
CONTROLS = [
    ("AC-2", "Privileged account review", "Accounts reviewed on time"),
    ("VM-1", "Patch management", "Critical patches missed past SLA"),
    ("LG-4", "Log collection", "Sources forwarding logs"),
    ("IR-3", "Phishing response", "Reports not triaged within 24h"),
    ("MF-5", "Multi-factor enforcement", "Logins protected by MFA"),
    ("EN-6", "Encryption at rest", "Volumes encrypted"),
    ("BK-7", "Backup restore testing", "Restore tests passed"),
    ("DL-8", "Data loss prevention", "Outbound alerts closed in SLA"),
    ("CM-9", "Configuration baseline", "Hosts matching baseline"),
    ("TR-10", "Training completion", "Staff completing awareness training"),
]
DIR_CUE = {"at_least": ["at least", "minimum of"], "at_most": ["no more than", "at most"]}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def fmt_num(v, style):
    if style % 2 == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    org = ORGS[h(seed, n, 0) % len(ORGS)]
    period = PERIODS[h(seed, n, 1) % len(PERIODS)]
    count = 2 + h(seed, n, 2) % 4
    idxs = []
    k = 0
    while len(idxs) < count:
        c = h(seed, n, 10 + k) % len(CONTROLS)
        if c not in idxs:
            idxs.append(c)
        k += 1
    style = h(seed, n, 3)
    controls = []
    for j, ci in enumerate(idxs):
        cid, cname, iname = CONTROLS[ci]
        direction = "at_least" if h(seed, n, 20 + j) % 2 == 0 else "at_most"
        pop = 20 + h(seed, n, 30 + j) % 1500
        if direction == "at_least":
            target = 80 + h(seed, n, 40 + j) % 19
            thr = target - (3 + h(seed, n, 50 + j) % 10)
            rate_frac = (target + (h(seed, n, 60 + j) % 11) - 5) / 100.0
        else:
            target = 2 + h(seed, n, 40 + j) % 9
            thr = target + (3 + h(seed, n, 50 + j) % 10)
            rate_frac = (target + (h(seed, n, 60 + j) % 9) - 4) / 100.0
        rate_frac = max(0.0, min(1.0, rate_frac))
        counted = int(round(rate_frac * pop))
        controls.append({
            "control_id": cid,
            "control_name": cname,
            "indicator_name": iname,
            "direction": direction,
            "counted": counted,
            "population": pop,
            "target_percent": target,
            "threshold_percent": thr,
        })
    facts = {"organization": org, "review_period": period, "controls": controls}
    lines = []
    lines.append(f"{org} Security Control Performance Review, {period}")
    lines.append("")
    for i, c in enumerate(controls):
        dcue = DIR_CUE[c["direction"]][(h(seed, n, 70 + i) % 2)]
        cnt = fmt_num(c["counted"], style + i)
        pop = fmt_num(c["population"], style + i + 1)
        if (style + i) % 3 == 0:
            lines.append(f"{c['control_id']} | {c['control_name']} | {c['indicator_name']} | {cnt} of {pop} | goal {dcue} {c['target_percent']}% | escalate at {c['threshold_percent']}%")
        elif (style + i) % 3 == 1:
            lines.append(f"Control {c['control_id']}, {c['control_name']}: indicator '{c['indicator_name']}' counted {cnt} out of {pop} (qty). Target {dcue} {c['target_percent']} percent; escalation threshold {c['threshold_percent']} percent.")
        else:
            lines.append(f"- {c['control_name']} ({c['control_id']}) -- {c['indicator_name']}: {cnt} of {pop}; goal is {dcue} {c['target_percent']}%, threshold {c['threshold_percent']}% YTD.")
    text = "\n".join(lines)
    if style % 2 == 1:
        text = text.replace("Security Control Performance Review", "Security Control Performance Review (ctl)", 1)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
