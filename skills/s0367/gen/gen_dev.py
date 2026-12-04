import argparse
import hashlib
import json
import sys

SEV = ["critical", "high", "medium", "low", "informational"]
SEV_CUES = {
    "critical": ["critical", "sev 1"],
    "high": ["high", "sev 2"],
    "medium": ["medium", "moderate", "sev 3"],
    "low": ["low", "sev 4"],
    "informational": ["informational", "info", "sev 5"],
}
STAT = ["open", "remediated", "accepted", "false_positive"]
STAT_CUES = {
    "open": ["open", "unresolved"],
    "remediated": ["remediated", "fixed"],
    "accepted": ["accepted", "risk accepted"],
    "false_positive": ["false positive", "not reproducible"],
}
TITLES = [
    "Reflected XSS in search", "Default credentials on admin console",
    "Verbose server banner", "Outdated TLS protocol enabled",
    "SQL injection in login form", "Missing rate limiting on API",
    "Directory listing enabled", "Weak SSH key exchange",
    "Unpatched OpenSSL library", "Clickjacking on settings page",
]
HOSTS = ["app01.corp.example", "db02.corp.example", "mail.corp.example",
         "web03.lab.example", "vpn.branch.example", "hr-portal.corp.example"]
ENGAGE = ["Northwind Web Assessment Q3", "Harbor Lab Review", "Ridgeline External Test",
          "Copperfield Internal Scan", "Bluewater API Audit"]


def h(seed, n, k=""):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seq, seed, n, k=""):
    return seq[h(seed, n, k) % len(seq)]


def build(seed, n):
    eng = pick(ENGAGE, seed, n, "e")
    count = 2 + h(seed, n, "c") % 4
    findings = []
    for i in range(count):
        sev = SEV[(h(seed, n, f"s{i}") + i) % len(SEV)]
        stat = STAT[(h(seed, n, f"t{i}") + i) % len(STAT)]
        fid = f"PT-{(n * 7 + i + seed * 31) % 900 + 100:03d}"
        host = pick(HOSTS, seed, n, f"h{i}")
        title = pick(TITLES, seed, n, f"ti{i}")
        findings.append({"id": fid, "host": host, "title": title,
                         "severity": sev, "status": stat,
                         "sev_cue": pick(SEV_CUES[sev], seed, n, f"sc{i}"),
                         "stat_cue": pick(STAT_CUES[stat], seed, n, f"tc{i}")})
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Engagement log: {eng}")
        lines.append("ID | Host | Finding | Rating | State")
        for f in findings:
            lines.append(f"{f['id']} | {f['host']} | {f['title']} | {f['sev_cue']} | {f['stat_cue']}")
    elif style == 1:
        lines.append(f"Testers wrapped the {eng} work this week.")
        for f in findings:
            lines.append(f"Item {f['id']} on {f['host']} is titled \"{f['title']}\"; rated {f['sev_cue']} and currently {f['stat_cue']}.")
    else:
        lines.append("Packet contents:")
        lines.append(f"Cover note for {eng}.")
        for f in findings:
            lines.append(f"- Record {f['id']}: host {f['host']}, {f['title']}, severity {f['sev_cue']}, status {f['stat_cue']}.")
    text = "\n".join(lines)
    facts = {"engagement": eng, "findings": [
        {k: f[k] for k in ("id", "host", "title", "severity", "status")} for f in findings]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = []
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        out.append({"id": f"d-s{a.seed}-t367-{n:02d}", "sample_no": 367,
                    "input": text, "facts": facts})
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
