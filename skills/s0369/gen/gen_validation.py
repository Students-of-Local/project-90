import argparse
import hashlib
import json
import sys

CONTROL_POOL = [
    ("AC-2 Account Review", "accounts reviewed on time (%)", "pct"),
    ("SI-2 Patch Management", "mean days to patch critical flaws", "days"),
    ("CP-9 Backup Verification", "restore tests passed (%)", "pct"),
    ("IA-5 MFA Coverage", "users enrolled (%)", "pct"),
    ("AU-6 Log Review", "alerts triaged within SLA (%)", "pct"),
    ("SC-7 Boundary Defense", "stale rules per 1000", "count"),
    ("RA-5 Vulnerability Scanning", "critical vulnerabilities open", "count"),
    ("IR-4 Incident Handling", "mean time to detect (minutes)", "num"),
    ("CM-6 Configuration Baseline", "compliant endpoints (%)", "pct"),
    ("AC-17 Remote Access", "remote sessions logged (%)", "pct"),
    ("CP-2 Contingency Testing", "failover tests completed", "count"),
    ("SA-11 Evidence Package", "transactions reviewed", "bigcount"),
]

VENDOR_POOL = [
    ("Harbor Supply Co Firewall Rules", "stale rules per 1000", "count"),
    ("Northwind Traders Endpoint Agent", "compliant endpoints (%)", "pct"),
    ("Cobalt Ridge Backup Service", "restore tests passed (%)", "pct"),
    ("Meridian Freight VPN Gateway", "users enrolled (%)", "pct"),
    ("Lumen Analytics Log Pipeline", "alerts triaged within SLA (%)", "pct"),
    ("Vantage Point Data Vault", "records reconciled", "bigcount"),
]

HIGHER_CUES = ["at least", "minimum of", "floor of"]
LOWER_CUES = ["at most", "maximum of", "no more than"]

UNITS = ["Retail Banking", "Cloud Platform", "Corporate IT",
         "Third-Party Risk", "Payments Operations", "Data Center East",
         "Wealth Management", "Supply Chain Systems"]
PERIODS = ["Q1 FY24", "Q2 FY24", "Q3 FY24", "Q4 FY24",
           "H1 FY25", "the 2024 mid-year review cycle",
           "the March 2024 control testing window", "FY24 year-end assessment"]
VENDORS = ["Harbor Supply Co", "Northwind Traders", "Cobalt Ridge",
           "Meridian Freight", "Lumen Analytics", "Vantage Point Logistics"]


def digest(seed, i, tag):
    return hashlib.sha256(("%s-%d-%s" % (seed, i, tag)).encode()).digest()


def shuffle(lst, d):
    for k in range(len(lst) - 1, 0, -1):
        j = d[k % len(d)] % (k + 1)
        lst[k], lst[j] = lst[j], lst[k]


def make_values(kind, dc):
    if kind == "pct":
        target = 85 + dc[0] % 15
        delta = (dc[1] % 21) - 15
        measured = target + delta
        if dc[2] % 5 == 0:
            measured = target
        measured = max(0, min(100, measured))
        return target, measured
    if kind == "days":
        target = 3 + dc[0] % 12
        measured = target + (dc[1] % 9) - 4
        if measured < 0:
            measured = 0
        if dc[2] % 3 == 0:
            return target, measured + 0.5
        return target, measured
    if kind == "count":
        target = dc[0] % 31
        measured = target + (dc[1] % 15) - 7
        if measured < 0:
            measured = 0
        return target, measured
    if kind == "bigcount":
        target = 1000 + (dc[0] % 49) * 1000
        measured = target + (dc[1] % 2001) - 1000
        if measured < 0:
            measured = 0
        return target, measured
    target = 5 + dc[0] % 60
    measured = target + (dc[1] % 41) - 20
    if measured < 0:
        measured = 0
    return target, measured


def fmt(v):
    if isinstance(v, float):
        return repr(v)
    if v >= 1000:
        return "{:,}".format(v)
    return str(v)


def build_row(seed, i):
    d0 = digest(seed, i, "meta")
    n = 3 + d0[0] % 6
    cand = list(CONTROL_POOL + VENDOR_POOL)
    shuffle(cand, digest(seed, i, "shuf"))
    chosen = cand[:n]
    controls = []
    for idx, (name, indicator, kind) in enumerate(chosen):
        dc = digest(seed, i, "c%d" % idx)
        target, measured = make_values(kind, dc)
        if dc[3] & 1:
            direction = "higher_better"
            cue = HIGHER_CUES[dc[4] % 3]
        else:
            direction = "lower_better"
            cue = LOWER_CUES[dc[4] % 3]
        controls.append({
            "name": name, "indicator": indicator, "kind": kind,
            "direction": direction, "cue": cue,
            "target": target, "measured": measured,
        })
    dirs = set(c["direction"] for c in controls)
    if len(dirs) == 1:
        c = controls[0]
        fx = digest(seed, i, "fix")[0] % 3
        if c["direction"] == "higher_better":
            c["direction"] = "lower_better"
            c["cue"] = LOWER_CUES[fx]
        else:
            c["direction"] = "higher_better"
            c["cue"] = HIGHER_CUES[fx]
    meta = {
        "unit": UNITS[d0[3] % len(UNITS)],
        "period": PERIODS[d0[4] % len(PERIODS)],
        "vendor": VENDORS[d0[5] % len(VENDORS)],
        "docid": "v-" + digest(seed, i, "id").hex()[:12],
    }
    return controls, meta


def r_table(controls, m):
    lines = ["Security Control Effectiveness Scorecard",
             "Business unit: %s" % m["unit"],
             "Period: %s" % m["period"],
             "Workpaper ref: %s" % m["docid"], "",
             "| Control | Indicator | Target | Measured |",
             "|---|---|---|---|"]
    for c in controls:
        lines.append("| %s | %s | %s %s | %s |" %
                     (c["name"], c["indicator"], c["cue"], fmt(c["target"]), fmt(c["measured"])))
    lines.append("")
    lines.append("Figures pulled from the %s control testing cycle; analyst to assess each indicator against its threshold." % m["period"])
    return "\n".join(lines)


def r_workpaper(controls, m):
    lines = ["Internal Audit Workpaper %s" % m["docid"],
             "Engagement: %s security controls quality review" % m["period"],
             "Business unit under review: %s" % m["unit"], "",
             "The following performance indicators were sampled during fieldwork:"]
    for k, c in enumerate(controls, 1):
        lines.append("%d. %s. The indicator %s came in at %s for the period, against a target %s %s." %
                     (k, c["name"], c["indicator"], fmt(c["measured"]), c["cue"], fmt(c["target"])))
    lines.append("")
    lines.append("Conclusion pending the analyst's assessment of each indicator relative to its threshold.")
    return "\n".join(lines)


def r_dashboard(controls, m):
    lines = ["GRC Dashboard Export", "snapshot: %s" % m["period"],
             "workpaper: %s" % m["docid"], "unit: %s" % m["unit"], "-----"]
    for c in controls:
        lines.append("[%s]" % c["name"])
        lines.append("indicator: %s" % c["indicator"])
        lines.append("threshold: %s %s" % (c["cue"], fmt(c["target"])))
        lines.append("observed: %s" % fmt(c["measured"]))
        lines.append("-----")
    return "\n".join(lines)


def r_vendor(controls, m):
    lines = ["Vendor Security Assessment - %s" % m["vendor"],
             "Assessment window: %s" % m["period"],
             "Reviewer: third-party risk desk", ""]
    for c in controls:
        lines.append("Control %s: %s measured %s; the contractual requirement is %s %s." %
                     (c["name"], c["indicator"], fmt(c["measured"]), c["cue"], fmt(c["target"])))
    lines.append("")
    lines.append("Analyst to rate each control as meeting or missing the requirement.")
    return "\n".join(lines)


def r_register(controls, m):
    lines = ["# control register %s %s period %s" % (m["unit"], m["docid"], m["period"]),
             "control,indicator,requirement,actual"]
    for c in controls:
        lines.append('"%s","%s","%s %s","%s"' %
                     (c["name"], c["indicator"], c["cue"], fmt(c["target"]), fmt(c["measured"])))
    return "\n".join(lines)


def r_memo(controls, m):
    lines = ["From: GRC Analyst",
             "Subject: %s control quality - %s" % (m["period"], m["docid"]),
             "Team,", "",
             "Here is where each control landed this period for %s." % m["unit"]]
    for c in controls:
        lines.append("- %s: %s is %s; we need %s %s." %
                     (c["name"], c["indicator"], fmt(c["measured"]), c["cue"], fmt(c["target"])))
    lines.append("")
    lines.append("Please review before the committee pack is due.")
    return "\n".join(lines)


def r_briefing(controls, m):
    lines = ["Risk Committee Briefing - %s" % m["period"],
             "Prepared under workpaper %s for %s" % (m["docid"], m["unit"]), ""]
    for c in controls:
        lines.append("* %s - %s: %s observed vs. %s %s required." %
                     (c["name"], c["indicator"], fmt(c["measured"]), c["cue"], fmt(c["target"])))
    lines.append("")
    lines.append("Management will grade each control's quality from the indicators above.")
    return "\n".join(lines)


def r_tool(controls, m):
    lines = ["=== Control Test Results ===",
             "run_id: %s" % m["docid"],
             "cycle: %s" % m["period"],
             "scope: %s" % m["unit"]]
    for c in controls:
        lines.append("control: %s" % c["name"])
        lines.append("  metric: %s" % c["indicator"])
        lines.append("  goal: %s %s" % (c["cue"], fmt(c["target"])))
        lines.append("  result: %s" % fmt(c["measured"]))
    return "\n".join(lines)


TEMPLATES = [r_table, r_workpaper, r_dashboard, r_vendor,
             r_register, r_memo, r_briefing, r_tool]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", required=True)
    p.add_argument("--per-task", type=int, required=True)
    args = p.parse_args()
    seed = args.seed
    total = args.per_task
    base = digest(seed, 0, "tpl")[0] % len(TEMPLATES)
    rows = []
    for i in range(total):
        controls, meta = build_row(seed, i)
        tmpl = TEMPLATES[(base + i) % len(TEMPLATES)]
        text = tmpl(controls, meta)
        facts = {"controls": [
            {"control_name": c["name"], "indicator": c["indicator"],
             "direction": c["direction"], "target": c["target"],
             "measured": c["measured"]} for c in controls]}
        rows.append({"id": meta["docid"], "sample_no": 369,
                     "input": text, "facts": facts})
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
