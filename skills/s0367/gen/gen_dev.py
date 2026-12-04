import argparse
import hashlib
import json

CLIENTS = ["Harbor Supply Co", "Northwind Freight", "Alder Bank Ltd", "Pinecrest Health", "Summit Retail Group"]
ASSETS = ["ledger-api.internal", "portal.example-corp.test", "vpn-gw.lab.example", "hr-app.internal", "billing.example-corp.test", "files.lab.example"]
TITLES = [
    "Default credentials on admin console",
    "Verbose stack traces in error responses",
    "Missing rate limiting on login",
    "Outdated TLS protocol enabled",
    "Reflected XSS in search parameter",
    "Directory listing exposed on static path",
    "SQL injection in report filter",
    "Weak session token entropy",
]
SEV_CUES = {
    "critical": ["critical", "sev 1"],
    "high": ["high", "sev 2"],
    "medium": ["medium", "moderate", "sev 3"],
    "low": ["low", "sev 4"],
    "informational": ["informational", "info", "sev 5"],
}
STATUS_CUES = {
    "open": ["open", "unresolved"],
    "remediated": ["remediated", "fixed"],
    "accepted_risk": ["accepted risk", "risk accepted"],
    "false_positive": ["false positive", "not reproducible"],
}
RETEST_CUES = {
    "yes": ["retested: yes", "retest passed", "retested"],
    "no": ["retested: no", "not retested"],
}
CVSS_BY_SEV = {"critical": "9.8", "high": "7.5", "medium": "5.3", "low": "3.1", "informational": "0.0"}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    client = CLIENTS[h(seed, n, "c") % len(CLIENTS)]
    day = 1 + h(seed, n, "d") % 28
    month = 1 + h(seed, n, "m") % 12
    end = f"2026-{month:02d}-{day:02d}"
    testers = 2 + h(seed, n, "t") % 3
    nf = 2 + h(seed, n, "nf") % 2
    sevs = list(SEV_CUES.keys())
    stats = list(STATUS_CUES.keys())
    findings = []
    for i in range(nf):
        sev = sevs[h(seed, n, f"s{i}") % len(sevs)]
        st = stats[h(seed, n, f"st{i}") % len(stats)]
        ret = "yes" if h(seed, n, f"r{i}") % 2 else "no"
        fid = f"PT-{400 + (h(seed, n, f'id{i}') % 500):04d}"
        title = TITLES[h(seed, n, f"ti{i}") % len(TITLES)]
        asset = ASSETS[h(seed, n, f"a{i}") % len(ASSETS)]
        steps = 1 + h(seed, n, f"sp{i}") % 6
        findings.append({
            "finding_id": fid, "title": title, "severity": sev, "asset": asset,
            "status": st, "cvss": CVSS_BY_SEV[sev], "steps": steps, "retested": ret,
            "sev_cue": SEV_CUES[sev][h(seed, n, f"sc{i}") % len(SEV_CUES[sev])],
            "st_cue": STATUS_CUES[st][h(seed, n, f"stc{i}") % len(STATUS_CUES[st])],
            "ret_cue": RETEST_CUES[ret][h(seed, n, f"rc{i}") % len(RETEST_CUES[ret])],
        })
    layout = h(seed, n, "layout") % 3
    lines = []
    if layout == 0:
        lines.append(f"Engagement log - {client}")
        lines.append(f"Test window closes {end}; testers on roster: {testers}")
        lines.append("ID | Title | Asset | Severity | Status | CVSS | Repro steps | Retest")
        for f in findings:
            lines.append(f"{f['finding_id']} | {f['title']} | {f['asset']} | {f['sev_cue']} | {f['st_cue']} | {f['cvss']} | {f['steps']} numbered steps | {f['ret_cue']}")
    elif layout == 1:
        lines.append(f"Working notes for the {client} test. The testing window ended {end} and the roster lists {testers} testers.")
        for f in findings:
            lines.append(f"Finding {f['finding_id']} ({f['title']}) affects {f['asset']}, rated {f['sev_cue']} with CVSS {f['cvss']}. Status is {f['st_cue']}, reproduction runs to {f['steps']} numbered steps, and it is {f['ret_cue']}.")
    else:
        lines.append(f"[Doc 1] Client: {client}. Test window end: {end}. Testers: {testers}.")
        lines.append("[Doc 2] Findings:")
        for f in findings:
            lines.append(f"- {f['finding_id']}: {f['title']}; asset {f['asset']}; severity {f['sev_cue']}; status {f['st_cue']}; CVSS base {f['cvss']}; steps listed {f['steps']}; {f['ret_cue']}.")
    text = "\n".join(lines)
    facts = {
        "engagement": {"client_name": client, "test_window_end": end, "tester_count": testers},
        "findings": [
            {"finding_id": f["finding_id"], "title": f["title"], "severity": f["severity"],
             "asset": f["asset"], "status": f["status"], "cvss_score": float(f["cvss"]),
             "repro_steps_count": f["steps"], "retested": f["retested"]}
            for f in findings
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t367-{n:02d}", "sample_no": 367, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
