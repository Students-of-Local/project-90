import argparse
import hashlib
import json
import sys

CONTROLS = [
    ("AC-02", "Privileged Access Review"),
    ("PM-07", "Patch Deployment"),
    ("IR-04", "Incident Response Drill"),
    ("AU-06", "Audit Log Review"),
    ("SC-07", "Boundary Protection"),
    ("CM-03", "Configuration Change Control"),
    ("SI-04", "System Monitoring"),
    ("MA-02", "Vulnerability Scanning"),
    ("IA-05", "Authenticator Rotation"),
    ("CP-09", "Backup Restoration Test"),
]

INDICATORS = {
    "percent": ["Accounts reviewed on time", "Endpoints compliant", "Tickets closed within SLA"],
    "hours": ["Critical patch time", "Mean time to contain", "Alert triage time"],
    "days": ["Days to rotate credentials", "Days to restore backup"],
    "count": ["Drills passed this year", "Unresolved findings", "Policy exceptions open"],
}

UNIT_PHRASES = {
    "percent": ["%", "percent"],
    "hours": ["hours", "hrs"],
    "days": ["days"],
    "count": ["count", "items", "events"],
}

DIR_PHRASES = {
    "higher_better": ["at least", ">=", "minimum", "higher is better"],
    "lower_better": ["at most", "<=", "maximum", "lower is better", "no more than"],
}


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def make_control(seed, n, j):
    r = h(seed, n, f"c{j}")
    cid, cname = CONTROLS[r % len(CONTROLS)]
    unit = ["percent", "hours", "days", "count"][(r >> 8) % 4]
    direction = ["higher_better", "lower_better"][(r >> 12) % 2]
    inds = INDICATORS[unit]
    indicator = inds[(r >> 16) % len(inds)]
    if unit == "percent":
        target = 80 + (r >> 20) % 16
        red = target - 5 - (r >> 24) % 15
        measured = max(0, min(100, target + ((r >> 28) % 21) - 10))
    elif unit == "hours" or unit == "days":
        target = 4 + (r >> 20) % 40
        red = target + 4 + (r >> 24) % 20
        measured = max(1, target + ((r >> 28) % 31) - 15)
    else:
        target = 2 + (r >> 20) % 8
        red = max(0, target - 1 - (r >> 24) % 3)
        measured = max(0, target + ((r >> 28) % 7) - 3)
    if direction == "lower_better":
        red = max(red, target + 1)
    else:
        red = min(red, target - 1) if target > 1 else 0
    return {
        "control_id": cid,
        "control_name": cname,
        "indicator": indicator,
        "unit": unit,
        "direction": direction,
        "measured": float(measured) if unit == "percent" and (r >> 30) % 2 else int(measured),
        "target": target,
        "red_line": red,
    }


def fmt(v):
    if isinstance(v, float) and v != int(v):
        return str(v)
    return str(int(v))


def render(seed, n, facts):
    style = h(seed, n, "style") % 3
    ctrls = facts["controls"]
    lines = []
    if style == 0:
        lines.append("Control | Name | Indicator | Result | Target | Red line")
        for c in ctrls:
            u = UNIT_PHRASES[c["unit"]][0]
            d = DIR_PHRASES[c["direction"]][0]
            lines.append(
                f"{c['control_id']} | {c['control_name']} | {c['indicator']} ({u}, {d}) | "
                f"{fmt(c['measured'])} | {fmt(c['target'])} | {fmt(c['red_line'])}"
            )
        lines.append("Report generated for the quarter.")
    elif style == 1:
        lines.append("Quarterly security control performance review.")
        for c in ctrls:
            u = UNIT_PHRASES[c["unit"]][1 % len(UNIT_PHRASES[c["unit"]])]
            d = DIR_PHRASES[c["direction"]][0]
            lines.append(
                f"Control {c['control_id']} ({c['control_name']}): indicator \"{c['indicator']}\" "
                f"measured {fmt(c['measured'])} {u} against a target of {fmt(c['target'])} "
                f"({d}); red line {fmt(c['red_line'])}."
            )
    else:
        lines.append("Packet of indicator sheets:")
        for c in ctrls:
            u = UNIT_PHRASES[c["unit"]][-1]
            d = DIR_PHRASES[c["direction"]][-1]
            lines.append(f"-- Sheet: {c['control_id']} {c['control_name']}")
            lines.append(f"Indicator: {c['indicator']}")
            lines.append(f"Measure unit: {u}; goal {d} {fmt(c['target'])}; escalation at {fmt(c['red_line'])}")
            lines.append(f"Period result: {fmt(c['measured'])}")
    return "\n".join(lines)


def build(seed, n):
    k = 1 + h(seed, n, "k") % 3
    ctrls = [make_control(seed, n, j) for j in range(k)]
    facts = {"controls": ctrls}
    text = render(seed, n, facts)
    return {
        "id": f"d-s{seed}-t369-{n:02d}",
        "sample_no": 369,
        "input": text,
        "facts": facts,
    }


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
