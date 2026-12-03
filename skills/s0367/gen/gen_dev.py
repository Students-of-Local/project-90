import argparse
import hashlib
import json

SEVERITIES = ["critical", "high", "medium", "low", "informational"]
SEV_CUES = {
    "critical": ["critical"],
    "high": ["high"],
    "medium": ["medium", "moderate"],
    "low": ["low"],
    "informational": ["informational", "info"],
}
STATUSES = ["open", "remediated", "accepted"]
STATUS_CUES = {
    "open": ["open"],
    "remediated": ["remediated", "fixed"],
    "accepted": ["accepted", "risk accepted"],
}

TITLES = [
    "SQL injection in login form",
    "Reflected cross-site scripting in search",
    "Default credentials on admin console",
    "Outdated TLS protocol enabled",
    "Directory listing exposed on static assets",
    "Missing rate limiting on password reset",
    "Verbose stack traces in error responses",
    "Unpatched library with known RCE",
]
HOSTS = [
    "portal.example.test",
    "api.internal.example.test",
    "billing-app.example.test",
    "10.20.30.41",
    "hr-tools.example.test",
    "vpn-gw.example.test",
]
EVIDENCE = [
    "Single quote in username returned database error.",
    "Payload <script>alert(1)</script> reflected unescaped.",
    "Login succeeded with vendor default password.",
    "Server negotiated TLS 1.0 handshake.",
    "Index of /assets listed backup archives.",
    "Forty reset requests accepted within one minute.",
    "Stack trace with file paths returned on malformed JSON.",
    "Version banner matched a library with public exploit.",
]
REMEDIATION = [
    "Use parameterized queries.",
    "Apply context-aware output encoding.",
    "Rotate credentials and enforce a password policy.",
    "Disable TLS 1.0 and 1.1.",
    "Disable directory listing in the web server.",
    "Add rate limiting and lockout on reset endpoints.",
    "Return generic error messages in production.",
    "Upgrade the library to a patched release.",
]
CVSS = [9.8, 8.1, 6.5, 5.3, 4.3, 3.1, 2.4, 9.1]


def pick(seed, n, salt, options):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return options[int(h, 16) % len(options)]


def make_row(seed, n):
    title = pick(seed, n, "title", TITLES)
    host = pick(seed, n, "host", HOSTS)
    idx = TITLES.index(title)
    evidence = pick(seed, n, "ev", EVIDENCE)
    remediation = pick(seed, n, "rem", REMEDIATION)
    severity = pick(seed, n, "sev", SEVERITIES)
    status = pick(seed, n, "status", STATUSES)
    cvss = CVSS[idx]
    cue_sev = pick(seed, n, "cuesev", SEV_CUES[severity])
    cue_st = pick(seed, n, "cuest", STATUS_CUES[status])
    style = int(hashlib.sha256(f"{seed}-{n}-style".encode()).hexdigest(), 16) % 3
    if style == 0:
        text = (f"Pentest record. Finding: {title} on host {host}. "
                f"Severity: {cue_sev}. CVSS base score {cvss}. "
                f"Evidence: {evidence} Remediation: {remediation} "
                f"Current status: {cue_st}.")
    elif style == 1:
        text = (f"Tester notes for {host}: the {cue_sev} severity issue "
                f"'{title}' carries a CVSS score of {cvss}. Observed: {evidence} "
                f"Recommended fix: {remediation} Status is {cue_st}.")
    else:
        text = (f"Entry {n}: {evidence} Host {host} shows {title}, rated "
                f"{cue_sev} with CVSS {cvss}. Remediation: {remediation} "
                f"Finding is {cue_st}.")
    facts = {
        "finding": {
            "title": title,
            "host": host,
            "severity": severity,
            "cvss_score": cvss,
            "evidence": evidence,
            "remediation": remediation,
            "status": status,
        }
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t367-{n:02d}",
            "sample_no": 367,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
