import argparse
import hashlib
import json

CATS = ["requirement", "interface", "data_model", "prerequisite", "install_step",
        "configuration", "verification", "contact", "license", "known_issue",
        "backup_schedule"]
CUES = {
    "requirement": ["Requirement", "Design requirement"],
    "interface": ["Interface", "API contract"],
    "data_model": ["Data model", "Schema"],
    "prerequisite": ["Prerequisite", "Before you install"],
    "install_step": ["Install step", "Installation step"],
    "configuration": ["Configuration", "Config setting"],
    "verification": ["Verification", "Post-install check"],
    "contact": ["Contact", "Support owner"],
    "license": ["License", "Licensing"],
    "known_issue": ["Known issue", "Limitation"],
    "backup_schedule": ["Backup schedule", "Backup"],
}
SCUES = {
    "confirmed": ["confirmed", "approved", "signed off"],
    "draft": ["draft", "TBD", "unreviewed"],
}
RES = ["orders", "badges", "invoices", "shipments", "tickets", "assets", "payments", "claims"]
FIRST = ["Harbor Supply", "Northwind", "Cedar Point", "Lumen Freight", "Redwood Clinic",
         "Alder Bay", "Summit Ridge", "Kestrel", "Maple Court", "Bluefin"]
SECOND = ["Order Gateway", "Badge Service", "Claims Portal", "Asset Tracker", "Billing Hub",
          "Ticket Router", "Shipment Console", "Payroll Bridge"]
TEAMS = ["network operations", "platform", "database", "service desk", "security"]
LIBS = ["Zlibx", "Quillparse", "Netmark", "Tallyjson"]
LVLS = ["INFO", "WARN", "DEBUG", "ERROR"]
ENVS = ["prod", "staging", "dr", "pilot"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def make_text(cat, r, comma):
    def f(v):
        return f"{v:,}" if comma else str(v)
    res = RES[r(1) % len(RES)]
    Res = res.capitalize()
    port = 1000 + r(2) % 8999
    t = r(3) % 5
    if cat == "requirement":
        opts = [
            f"The service must handle {f(500 + r(4) % 19500)} requests per second at peak.",
            f"Median response time must stay under {20 + r(4) % 480} ms.",
            "All traffic between tiers must use TLS 1.2 or later.",
            f"The system shall retain audit logs for {30 + r(4) % 700} days.",
            f"Failover to the standby node must complete within {5 + r(4) % 115} seconds.",
        ]
    elif cat == "interface":
        opts = [
            f"REST API exposes /{res} on port {port}.",
            f"The {res} service publishes JSON messages to topic {res}.events.",
            f"SFTP drop folder /inbound/{res} accepts CSV files up to {1 + r(4) % 200} MB.",
            f"gRPC service {Res}Sync listens on port {port}.",
            f"Webhook POST /{res}/callback returns 202 on success.",
        ]
    elif cat == "data_model":
        opts = [
            f"The {res} table keys on {res}_id.",
            f"The {res} table holds {4 + r(4) % 60} columns and is partitioned by month.",
            f"Each {res} record links to one account through account_id.",
            f"Table {res}_archive mirrors {res} with an added closed_on column.",
            f"Primary key of {res} is a composite of site_code and {res}_no.",
        ]
    elif cat == "prerequisite":
        opts = [
            f"Host runs Ubuntu {['20.04', '22.04', '24.04'][r(4) % 3]} with {8 * (1 + r(5) % 8)} GB RAM.",
            f"Open outbound port {port} to the license server before starting.",
            f"Java {[11, 17, 21][r(4) % 3]} runtime must be present on every node.",
            f"Create the service account svc_{res} with read access to the share.",
            f"At least {20 + r(4) % 400} GB of free disk is needed under /opt.",
        ]
    elif cat == "install_step":
        opts = [
            f"Run sudo ./install.sh --{ENVS[r(4) % 4]}.",
            f"Unpack the release archive to /opt/{res}.",
            f"Start the {res}d service with systemctl start {res}d.",
            f"Apply database migration {1 + r(4) % 90} with ./migrate up.",
            f"Copy cert.pem into /etc/{res}/tls before the first start.",
        ]
    elif cat == "configuration":
        opts = [
            f"Set POOL_SIZE={5 + r(4) % 95} in app.env.",
            f"Set LOG_LEVEL to {LVLS[r(4) % 4]} in config.yaml.",
            f"Session timeout is {5 + r(4) % 55} minutes in settings.ini.",
            f"Set MAX_UPLOAD_MB={1 + r(4) % 500} in {res}.env.",
            f"Point DB_HOST at the {res} replica in app.env.",
        ]
    elif cat == "verification":
        opts = [
            "curl /health returns 200.",
            f"Run ./smoke_test.sh and expect {6 + r(4) % 40} passed checks.",
            f"The {res} dashboard shows all nodes green.",
            f"A test message on /{res} appears in the log within {2 + r(4) % 28} seconds.",
            f"Query SELECT count(*) FROM {res} returns a non-zero value.",
        ]
    elif cat == "contact":
        opts = [
            f"Escalate to the NOC at ext {1000 + r(4) % 8999}.",
            f"Page the on-call engineer through the {TEAMS[r(4) % 5]} rota.",
            f"Questions go to the {TEAMS[r(4) % 5]} team during business hours.",
            f"Vendor support line is open on weekdays, ticket prefix {res[:3].upper()}.",
            f"Ask the {TEAMS[r(4) % 5]} lead for after-hours access.",
        ]
    elif cat == "license":
        opts = [
            f"Runtime license covers {f(10 * (1 + r(4) % 300))} named seats until 20{26 + r(5) % 5}.",
            f"Third-party library {LIBS[r(4) % 4]} is under the Apache 2.0 license.",
            f"The vendor agreement allows {1 + r(4) % 12} production nodes.",
            f"License key renews every {6 * (1 + r(4) % 4)} months.",
            f"Source code stays internal and is not licensed for redistribution.",
        ]
    elif cat == "known_issue":
        opts = [
            f"Reports time out above {f(1000 * (5 + r(4) % 200))} rows.",
            f"Bulk import fails when a file has more than {f(1000 * (2 + r(4) % 90))} lines.",
            "Nightly export skips records edited after midnight.",
            f"The {res} search ignores accented characters.",
            f"Sessions drop after {2 + r(4) % 10} hours on the old load balancer.",
        ]
    else:
        opts = [
            f"Nightly dump at {r(4) % 24:02d}:00 UTC.",
            f"Weekly full backup runs Sunday at 01:30 and is kept {2 + r(4) % 12} weeks.",
            f"Transaction logs are shipped every {5 * (1 + r(4) % 12)} minutes.",
            f"Snapshots of the {res} volume are taken at {r(4) % 24:02d}:30 local time.",
            f"Backups are copied offsite on the first day of each month.",
        ]
    return opts[t]


def build(seed, n):
    name = FIRST[H(seed, n, "n1") % len(FIRST)] + " " + SECOND[H(seed, n, "n2") % len(SECOND)]
    ver = f"v{H(seed, n, 'v1') % 5}.{H(seed, n, 'v2') % 15}"
    comma = H(seed, n, "comma") % 2 == 0
    k = 3 + H(seed, n, "k") % 10
    entries = []
    seen = set()
    for j in range(k):
        if j == 0:
            cat = CATS[(seed * 10 + n) % 11]
        else:
            cat = CATS[H(seed, n, f"c{j}") % 11]
        text = None
        for a in range(30):
            def r(i, a=a, j=j):
                return H(seed, n, f"e{j}-{a}-{i}")
            cand = make_text(cat, r, comma)
            if cand not in seen:
                text = cand
                break
        if text is None:
            text = cand + f" Ref {j + 1}."
        seen.add(text)
        st = "draft" if H(seed, n, f"s{j}") % 5 < 2 else "confirmed"
        entries.append({"text": text, "category": cat, "status": st})
    if len({e["status"] for e in entries}) == 1:
        entries[-1]["status"] = "draft" if entries[-1]["status"] == "confirmed" else "confirmed"
    hstyle = H(seed, n, "hs") % 4
    lstyle = H(seed, n, "ls") % 4
    if hstyle == 0:
        head = f"{name} handover notes, document version {ver}\n\n"
    elif hstyle == 1:
        head = f"Handover notes\nSystem: {name}\nDoc version: {ver}\n\n"
    elif hstyle == 2:
        head = (f"Please plan the documentation for the {name} (doc {ver}). "
                f"Raw notes from the engineer follow.\n\n")
    else:
        head = f"HANDOVER - rev {ver} - {name}\n\n"
    lines = []
    for j, e in enumerate(entries):
        lab = CUES[e["category"]][H(seed, n, f"l{j}") % 2]
        stc = SCUES[e["status"]][H(seed, n, f"t{j}") % 3]
        i = j + 1
        if lstyle == 0:
            lines.append(f"{i}. {lab} ({stc}): {e['text']}")
        elif lstyle == 1:
            lines.append(f"{i}) [{lab} / {stc}] {e['text']}")
        elif lstyle == 2:
            lines.append(f"Note {i} - {lab} - {stc}. {e['text']}")
        else:
            lines.append(f"| {i} | {lab} | {stc} | {e['text']} |")
    tail = ""
    if H(seed, n, "tail") % 3 == 0:
        tail = "\n\nSent from the platform team."
    inp = head + "\n".join(lines) + tail
    facts = {"system_name": name, "doc_version": ver, "entries": entries}
    return inp, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    used = set()
    for n in range(a.per_task):
        inp, facts = build(a.seed, n)
        key = " ".join(inp.lower().split())
        if key in used:
            inp += "\n\nRef " + str(n)
        used.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t285-{n:02d}", "sample_no": 285,
                          "input": inp, "facts": facts}))


if __name__ == "__main__":
    main()
