import argparse
import hashlib
import json
import sys

FAMILY = "s0369"
SAMPLE_NO = 369
N_CONTROLS_CHOICES = [3, 4, 5]

NAMES = [
    ("AC-2 Account Review", "accounts reviewed on time (%)", "higher_better"),
    ("SI-2 Patch Management", "mean days to patch critical flaws", "lower_better"),
    ("CP-9 Backup Verification", "restore tests passed (%)", "higher_better"),
    ("IA-5 MFA Coverage", "users enrolled (%)", "higher_better"),
    ("AU-6 Log Review", "alerts triaged within SLA (%)", "higher_better"),
    ("SC-7 Boundary Protection", "open inbound exceptions", "lower_better"),
    ("CM-6 Config Baseline", "hosts matching baseline (%)", "higher_better"),
    ("IR-4 Incident Handling", "median hours to contain", "lower_better"),
    ("RA-5 Vulnerability Scans", "scans completed on schedule (%)", "higher_better"),
    ("AT-2 Security Training", "staff completing training (%)", "higher_better"),
    ("MP-6 Media Sanitization", "unverified wipes per quarter", "lower_better"),
    ("PE-3 Physical Access", "badge revocations within 1 day (%)", "higher_better"),
]

VENDORS = ["Harbor Supply Co", "Northwind Ltd", "Bluefin Systems", "Kestrel Labs"]

LAYOUTS = ["table", "prose", "packet"]

DIR_CUES = {
    "higher_better": ["at least", "minimum of", "floor of"],
    "lower_better": ["at most", "maximum of", "no more than"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(v, comma):
    if comma and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    k = N_CONTROLS_CHOICES[h(seed, n, "k") % len(N_CONTROLS_CHOICES)]
    layout = LAYOUTS[h(seed, n, "lay") % len(LAYOUTS)]
    controls = []
    used = set()
    for i in range(k):
        idx = h(seed, n, f"c{i}") % len(NAMES)
        while idx in used:
            idx = (idx + 1) % len(NAMES)
        used.add(idx)
        name, ind, direction = NAMES[idx]
        target = 5 + h(seed, n, f"t{i}") % 90 if direction == "higher_better" else 1 + h(seed, n, f"t{i}") % 30
        # spread measured across both sides and exactly at boundary
        mode = h(seed, n, f"m{i}") % 4
        if mode == 0:
            measured = target
        elif direction == "higher_better":
            measured = target + (h(seed, n, f"d{i}") % 10) if mode == 1 else max(0, target - 1 - h(seed, n, f"d{i}") % 15)
        else:
            measured = target - (h(seed, n, f"d{i}") % 4) if mode == 1 else target + 1 + h(seed, n, f"d{i}") % 12
        if measured < 0:
            measured = 0
        if direction == "higher_better":
            measured = min(measured, 100) if "%" in ind else measured
        controls.append({
            "control_name": name,
            "indicator": ind,
            "direction": direction,
            "target": target,
            "measured": measured,
        })
    comma = h(seed, n, "comma") % 2 == 0
    vendor = VENDORS[h(seed, n, "v") % len(VENDORS)]
    if h(seed, n, "vend") % 3 == 0 and controls:
        controls[0]["control_name"] = f"{vendor} Firewall Rules"
        controls[0]["indicator"] = "stale rules per 1000"
        controls[0]["direction"] = "lower_better"
    facts = {"controls": controls}
    lines = []
    if layout == "table":
        lines.append("Security Controls Scorecard - Q3")
        lines.append("Control | Indicator | Target | Measured")
        for c in controls:
            cue = DIR_CUES[c["direction"]][h(seed, n, c["control_name"]) % 3]
            lines.append(f"{c['control_name']} | {c['indicator']} ({cue} {fmt_num(c['target'], comma)}) | {fmt_num(c['target'], comma)} | {fmt_num(c['measured'], comma)}")
        lines.append("Scorecard prepared for the quarterly security review.")
    elif layout == "prose":
        parts = ["The quarterly scorecard lists the following controls."]
        for c in controls:
            cue = DIR_CUES[c["direction"]][h(seed, n, c["control_name"]) % 3]
            parts.append(f"{c['control_name']} tracks {c['indicator']} with a target {cue} {fmt_num(c['target'], comma)}; the period measured {fmt_num(c['measured'], comma)}.")
        lines.append(" ".join(parts))
    else:
        lines.append("Packet: scorecard excerpts")
        for j, c in enumerate(controls):
            cue = DIR_CUES[c["direction"]][h(seed, n, c["control_name"]) % 3]
            lines.append(f"Doc {j + 1}: {c['control_name']}")
            lines.append(f"  Indicator: {c['indicator']}; target {cue} {fmt_num(c['target'], comma)}; measured {fmt_num(c['measured'], comma)}")
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
