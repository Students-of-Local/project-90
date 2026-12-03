import argparse
import hashlib
import json
import sys

def sha256_hash(seed: str, n: int) -> bytes:
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()

def choose(hash_bytes: bytes, options: list, idx: int = 0):
    val = int.from_bytes(hash_bytes[idx:idx+4], 'little')
    return options[val % len(options)]

def choose_float(hash_bytes: bytes, idx: int, min_val: float, max_val: float) -> float:
    val = int.from_bytes(hash_bytes[idx:idx+4], 'little')
    return min_val + (val / 0xFFFFFFFF) * (max_val - min_val)

def choose_int(hash_bytes: bytes, idx: int, max_val: int) -> int:
    val = int.from_bytes(hash_bytes[idx:idx+4], 'little')
    return val % max_val

def generate_finding(seed: str, n: int):
    h = sha256_hash(seed, n)
    titles = [
        "SQL Injection in Login Form",
        "Cross-Site Scripting in Search Page",
        "Insecure Direct Object Reference in API",
        "Broken Authentication in Password Reset",
        "Security Misconfiguration in Cloud Storage",
        "Sensitive Data Exposure in Logs",
        "Missing Access Control in Admin Panel",
        "Cross-Site Request Forgery in Profile Update",
        "Using Components with Known Vulnerabilities",
        "Insufficient Logging and Monitoring"
    ]
    hosts = [
        "portal.example.test",
        "api.example.test",
        "app.example.test",
        "admin.example.test",
        "storage.example.test",
        "logs.example.test",
        "dashboard.example.test",
        "profile.example.test",
        "legacy.example.test",
        "monitor.example.test"
    ]
    severities = ["critical", "high", "medium", "low", "informational"]
    statuses = ["open", "remediated", "accepted"]
    evidence_list = [
        "Single quote in username returned database error.",
        "Script tag injected in search parameter executed in browser.",
        "Changing user ID in request returned another user's data.",
        "Password reset token predictable and reusable.",
        "Storage bucket publicly accessible with sensitive files.",
        "Credit card numbers found in application logs.",
        "Regular user accessed admin endpoint without authorization.",
        "Form submission without CSRF token changed user email.",
        "Outdated library with known RCE vulnerability.",
        "Failed login attempts not logged or alerted."
    ]
    remediation_list = [
        "Use parameterized queries.",
        "Implement output encoding and CSP.",
        "Enforce server-side authorization checks.",
        "Use cryptographically random tokens with expiration.",
        "Restrict bucket permissions and enable encryption.",
        "Remove sensitive data from logs and mask PII.",
        "Implement role-based access control.",
        "Add anti-CSRF tokens to all state-changing forms.",
        "Update to patched library version.",
        "Enable comprehensive logging and alerting."
    ]
    # severity cues: critical:[critical], high:[high], medium:[medium,moderate], low:[low], informational:[informational,info]
    # status cues: open:[open], remediated:[remediated,fixed], accepted:[accepted,risk accepted]
    severity_val = choose(h, severities, 0)
    status_val = choose(h, statuses, 4)
    cvss = choose_float(h, 8, 0.0, 10.0)
    cvss = round(cvss, 1)
    # pick wording for severity
    if severity_val == "medium":
        severity_word = choose(h, ["medium", "moderate"], 12)
    elif severity_val == "informational":
        severity_word = choose(h, ["informational", "info"], 12)
    else:
        severity_word = severity_val
    # pick wording for status
    if status_val == "remediated":
        status_word = choose(h, ["remediated", "fixed"], 16)
    elif status_val == "accepted":
        status_word = choose(h, ["accepted", "risk accepted"], 16)
    else:
        status_word = status_val
    title = choose(h, titles, 20)
    host = choose(h, hosts, 24)
    evidence = choose(h, evidence_list, 28)
    remediation = choose(h, remediation_list, 32)
    report_id = f"PT-{2000 + choose_int(h, 36, 1000):04d}"
    finding = {
        "title": title,
        "host": host,
        "severity": severity_val,
        "cvss_score": cvss,
        "evidence": evidence,
        "remediation": remediation,
        "status": status_val
    }
    # Build input text with varied format
    fmt = choose_int(h, 40, 10)
    if fmt == 0:
        # Plain text with labels
        input_text = (f"Report ID: {report_id}\n"
                      f"Vulnerability Title: {title}\n"
                      f"Affected Host: {host}\n"
                      f"Severity: {severity_word}\n"
                      f"CVSS Base Score: {cvss}\n"
                      f"Evidence: {evidence}\n"
                      f"Recommended Remediation: {remediation}\n"
                      f"Current Status: {status_word}")
    elif fmt == 1:
        # JSON
        input_text = json.dumps({
            "report_id": report_id,
            "finding": {
                "title": title,
                "host": host,
                "severity": severity_word,
                "cvss_score": cvss,
                "evidence": evidence,
                "remediation": remediation,
                "status": status_word
            }
        }, indent=2)
    elif fmt == 2:
        # XML
        input_text = (f"<report id='{report_id}'>\n"
                      f"  <finding>\n"
                      f"    <title>{title}</title>\n"
                      f"    <host>{host}</host>\n"
                      f"    <severity>{severity_word}</severity>\n"
                      f"    <cvss_score>{cvss}</cvss_score>\n"
                      f"    <evidence>{evidence}</evidence>\n"
                      f"    <remediation>{remediation}</remediation>\n"
                      f"    <status>{status_word}</status>\n"
                      f"  </finding>\n"
                      f"</report>")
    elif fmt == 3:
        # Markdown table
        input_text = (f"# Penetration Test Finding {report_id}\n\n"
                      f"| Field | Value |\n"
                      f"|-------|-------|\n"
                      f"| Title | {title} |\n"
                      f"| Host | {host} |\n"
                      f"| Severity | {severity_word} |\n"
                      f"| CVSS Score | {cvss} |\n"
                      f"| Evidence | {evidence} |\n"
                      f"| Remediation | {remediation} |\n"
                      f"| Status | {status_word} |\n")
    elif fmt == 4:
        # CSV line with header
        input_text = (f"report_id,title,host,severity,cvss_score,evidence,remediation,status\n"
                      f"{report_id},{title},{host},{severity_word},{cvss},{evidence},{remediation},{status_word}")
    elif fmt == 5:
        # YAML
        input_text = (f"report_id: {report_id}\n"
                      f"finding:\n"
                      f"  title: {title}\n"
                      f"  host: {host}\n"
                      f"  severity: {severity_word}\n"
                      f"  cvss_score: {cvss}\n"
                      f"  evidence: {evidence}\n"
                      f"  remediation: {remediation}\n"
                      f"  status: {status_word}")
    elif fmt == 6:
        # Python dict representation
        input_text = (f"finding = {{\n"
                      f"    'title': '{title}',\n"
                      f"    'host': '{host}',\n"
                      f"    'severity': '{severity_word}',\n"
                      f"    'cvss_score': {cvss},\n"
                      f"    'evidence': '{evidence}',\n"
                      f"    'remediation': '{remediation}',\n"
                      f"    'status': '{status_word}'\n"
                      f"}}")
    elif fmt == 7:
        # HTML table
        input_text = (f"<table>\n"
                      f"  <caption>Finding {report_id}</caption>\n"
                      f"  <tr><th>Field</th><th>Value</th></tr>\n"
                      f"  <tr><td>Title</td><td>{title}</td></tr>\n"
                      f"  <tr><td>Host</td><td>{host}</td></tr>\n"
                      f"  <tr><td>Severity</td><td>{severity_word}</td></tr>\n"
                      f"  <tr><td>CVSS Score</td><td>{cvss}</td></tr>\n"
                      f"  <tr><td>Evidence</td><td>{evidence}</td></tr>\n"
                      f"  <tr><td>Remediation</td><td>{remediation}</td></tr>\n"
                      f"  <tr><td>Status</td><td>{status_word}</td></tr>\n"
                      f"</table>")
    elif fmt == 8:
        # Key-value pairs
        input_text = (f"report_id={report_id}\n"
                      f"title={title}\n"
                      f"host={host}\n"
                      f"severity={severity_word}\n"
                      f"cvss_score={cvss}\n"
                      f"evidence={evidence}\n"
                      f"remediation={remediation}\n"
                      f"status={status_word}")
    else:
        # Free-form paragraph
        input_text = (f"In report {report_id}, a penetration test revealed {title.lower()} "
                      f"on host {host}. The vulnerability was rated {severity_word} "
                      f"with a CVSS score of {cvss}. Evidence: {evidence} "
                      f"Remediation: {remediation} Status: {status_word}.")
    return finding, input_text

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seed = args.seed
    per_task = args.per_task
    sample_nos = [367]
    for sample_no in sample_nos:
        for i in range(per_task):
            finding, input_text = generate_finding(seed, i)
            row_id = f"v-{seed}-{sample_no}-{i:02d}"
            facts = {"finding": finding}
            output = {
                "id": row_id,
                "sample_no": sample_no,
                "input": input_text,
                "facts": facts
            }
            print(json.dumps(output, ensure_ascii=False))

if __name__ == '__main__':
    main()
