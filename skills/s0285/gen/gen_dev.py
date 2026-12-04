import argparse
import hashlib
import json

KINDS = ["requirement", "architecture", "interface", "prerequisite", "install_step",
         "verify_step", "contact", "known_issue", "environment"]

CUES = {
    "requirement": ["Requirement:", "Req:", "Must meet:"],
    "architecture": ["Design:", "Architecture:", "Component:"],
    "interface": ["Interface:", "API:", "Protocol:"],
    "prerequisite": ["Prereq:", "Prerequisite:", "Before you install:"],
    "install_step": ["Step:", "Install:", "Run:"],
    "verify_step": ["Verify:", "Check:", "Test after install:"],
    "contact": ["Owner:", "Contact:", "On-call:"],
    "known_issue": ["Known issue:", "Caveat:", "Warning:"],
    "environment": ["Host:", "Environment:", "Network:"],
}

POOLS = {
    "requirement": [
        "Support {users} concurrent users",
        "Page load under {ms} ms at the 95th percentile",
        "Keep {days} days of audit logs",
        "Availability of {pct}% measured monthly",
        "Encrypt all data at rest with AES-256",
        "Recover from a failed node within {mins} minutes",
        "Handle {rate} requests per second at peak",
        "Retain customer records for {years} years",
        "Single sign-on through the corporate directory",
        "Nightly backup finished before 5 am",
    ],
    "architecture": [
        "Three-tier: web, app, database",
        "Stateless API servers behind a load balancer",
        "Message queue between the intake service and the worker pool",
        "PostgreSQL {pgv} primary with one read replica",
        "Cache layer in front of the catalog service",
        "Scheduler service triggers {jobs} batch jobs each night",
        "Static front end served from object storage",
        "Worker pool scales between 2 and {maxw} nodes",
        "Event bus connects the billing and shipping modules",
        "Single-page client talks to a gateway service",
    ],
    "interface": [
        "REST over HTTPS, JSON bodies",
        "gRPC between the gateway and the pricing service",
        "SFTP drop for partner files, one CSV per day",
        "SAML 2.0 for login",
        "GET /api/v{apiv}/orders returns open orders",
        "Webhook POST to the partner URL on every shipment",
        "MQTT topic sensors/zone{zone}/temp, QoS 1",
        "SMTP relay on port 587 for notices",
        "LDAP bind on port 636",
        "Syslog over TCP to the log collector",
    ],
    "prerequisite": [
        "Install Java {jv} on the host",
        "Create the service account svc-{slug}",
        "Open firewall port {port} from the app subnet",
        "Provision {gb} GB of free disk under /var/data",
        "Python {pyv} or later available on the path",
        "Database user with create-table rights",
        "Valid TLS certificate copied to /etc/ssl/{slug}",
        "Download the release bundle from the artifact server",
        "NTP sync enabled on every node",
        "Docker {dv} or newer installed",
    ],
    "install_step": [
        "Unpack the release archive to /opt/{slug}",
        "Run setup.sh --prod",
        "Edit config/app.yaml and set the database host",
        "Load the schema with db/migrate.sql",
        "Copy the certificate into /etc/{slug}/tls",
        "Enable the service with systemctl enable {slug}",
        "Start the service with systemctl start {slug}",
        "Register the nightly job in cron",
        "Import the seed data from seed/{slug}.csv",
        "Restart the reverse proxy",
    ],
    "verify_step": [
        "Open /health and confirm status OK",
        "Log in as the test user and load the dashboard",
        "Confirm the service shows active in systemctl status",
        "Submit a sample order and see it in the queue within {secs} seconds",
        "Check that the log file has no ERROR lines after start",
        "Run the smoke test suite and expect {tests} passes",
        "Query /version and match build {build}",
        "Confirm the nightly job appears in the scheduler list",
        "Ping the replica and confirm lag under {lag} seconds",
        "Send a test email and check it arrives",
    ],
    "contact": [
        "{person}, platform team",
        "{person} (infrastructure), ext {ext}",
        "Pager rotation named {slug}-ops",
        "{person} for database questions",
        "Escalate to {person2} after {mins} minutes",
        "Vendor support line 555-{n4}",
        "Service desk queue {slug}-help",
        "{person2}, network team, ext {ext}",
        "{person2} owns the release calendar",
        "{person}, application support",
    ],
    "known_issue": [
        "Reports are slow after midnight",
        "Upload fails for files over {mb} MB",
        "Session timeout shows a blank page instead of the login form",
        "Date filter ignores the time zone on the export page",
        "Restart needed after a certificate change",
        "Search index lags up to {mins} minutes behind",
        "Duplicate emails go out if a job is retried",
        "Print preview breaks in older browsers",
        "Memory use climbs above {gb} GB after {days} days of uptime",
        "Replica falls behind during the nightly import",
    ],
    "environment": [
        "10.{a}.{b}.0/24 behind the site firewall",
        "Two Ubuntu {ub} virtual machines in the primary data center",
        "Host {slug}-app-01, {cores} cores, {gb} GB memory",
        "Staging mirrors production on the {zone} network",
        "VLAN {vlan} for the database tier",
        "Hostname {slug}-db-01 in rack {rack}",
        "Production in the east data center, disaster recovery in the west",
        "Network segment 172.16.{b}.0/23 with no internet egress",
        "Internal DNS name {slug}.corp.example",
        "Private cloud tenant with {cores} vCPUs reserved",
    ],
}

DESIGN = ["requirement", "architecture", "interface"]
INFO = ["contact", "known_issue", "environment"]
INSTALL = ["prerequisite", "install_step", "verify_step"]

ORGS = ["Harbor", "Linden", "Cedar Hill", "Maple Ridge", "Granite", "Willow Creek", "Northgate",
        "Bluebird", "Copperfield", "Ashford", "Riverbend", "Summit", "Oakmont", "Tidewater",
        "Pinecrest", "Juniper", "Fairview", "Stonebridge", "Lakeside", "Redwood", "Falcon", "Meadowbrook"]
SECOND = ["Supply Co", "Clinic", "Freight", "Credit Union", "Library", "Transit", "Dental",
          "Logistics", "Energy", "Farms", "School District", "Print Shop"]
PRODUCTS = ["Inventory Portal", "Scheduler", "Billing Gateway", "Records Archive", "Order Tracker",
            "Dispatch Console", "Payroll Bridge", "Asset Register", "Booking Engine", "Fleet Monitor",
            "Ticket Desk", "Claims Intake", "Parts Catalog", "Reporting Hub", "Document Vault"]

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kofi", "Ingrid", "Samir", "Lucia", "Owen",
         "Mei", "Rafael", "Hana", "Jonas", "Nadia", "Felix"]
LAST = ["Whitfield", "Okafor", "Brandt", "Castillo", "Lindqvist", "Mahmoud", "Teague", "Novak",
        "Ferreira", "Holloway", "Sato", "Duarte", "Kowalski", "Reyes", "Abbott", "Vance"]

CHATTER = ["(more below)", "TODO: ask finance about licences", "ignore the old wiki page, it is out of date",
           "not sure about the next one", "still waiting on the vendor for this part",
           "see the diagram on the whiteboard photo", "this part came from the phone call with ops",
           "will double check these numbers"]

TABLE_CHATTER = ["(see wiki diagram)", "(continued from the earlier draft)", "(unsure, ask ops)",
                 "(vendor to confirm)"]

PREFIXES = ["", "- ", "* ", "1. ", "1) ", "- ", ""]


def H(*parts):
    s = "-".join(str(p) for p in parts)
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(lst, *parts):
    return lst[H(*parts) % len(lst)]


def make_name(seed, key):
    style = H(seed, key, "nstyle") % 6
    org = pick(ORGS, seed, key, "org")
    prod = pick(PRODUCTS, seed, key, "prod")
    sec = pick(SECOND, seed, key, "sec")
    if style in (0, 1):
        return f"{org} {sec} {prod}"
    if style == 2:
        return f"{org} {prod}"
    if style == 3:
        return f"{org} {prod} {pick(['2', '3', 'v2', 'v4'], seed, key, 'ver')}"
    if style == 4:
        return f"{org.split()[0]}-{prod.split()[0]}"
    return f"{org} {sec} {prod.split()[0]}"


def make_slug(name):
    words = ["".join(ch for ch in w.lower() if ch.isalnum()) for w in name.replace("-", " ").split()]
    words = [w for w in words if w]
    return "-".join(words[:2]) if words else "app"


def make_vals(seed, key, slug):
    comma = H(seed, key, "comma") % 2 == 0

    def f(x):
        return f"{x:,}" if (comma and x >= 1000) else str(x)

    def n(tag, opts):
        return pick(opts, seed, key, "v", tag)

    first1 = n("p1f", FIRST)
    first2 = n("p2f", FIRST)
    return {
        "users": f(n("users", [120, 250, 400, 800, 1200, 2500, 12000, 40000])),
        "ms": f(n("ms", [300, 800, 1500, 2000, 2500])),
        "days": n("days", [7, 30, 90, 180, 365]),
        "pct": n("pct", ["99.5", "99.9", "99.95", "99"]),
        "mins": n("mins", [5, 10, 15, 30, 45]),
        "rate": f(n("rate", [50, 200, 1500, 3000, 10000])),
        "years": n("years", [3, 5, 7, 10]),
        "jobs": n("jobs", [4, 6, 12, 20]),
        "maxw": n("maxw", [6, 8, 12, 16]),
        "pgv": n("pgv", [13, 14, 15, 16]),
        "apiv": n("apiv", [1, 2, 3]),
        "zone": n("zone", ["3", "7", "12", "north", "lab"]),
        "jv": n("jv", [11, 17, 21]),
        "port": n("port", [443, 8080, 5432, 9200, 8443]),
        "gb": f(n("gb", [2, 4, 8, 16, 32, 64, 500, 1024])),
        "pyv": n("pyv", ["3.9", "3.10", "3.11", "3.12"]),
        "dv": n("dv", ["20.10", "24.0", "25.0"]),
        "secs": n("secs", [5, 10, 30, 60]),
        "tests": n("tests", [18, 24, 40, 112]),
        "build": n("build", [1041, 2207, 318, 4590]),
        "lag": n("lag", [1, 2, 5, 10]),
        "ext": n("ext", [4417, 5120, 3306, 7782]),
        "mb": n("mb", [10, 25, 50, 100]),
        "ub": n("ub", ["20.04", "22.04", "24.04"]),
        "cores": n("cores", [2, 4, 8, 16]),
        "vlan": n("vlan", [20, 110, 215, 330]),
        "rack": n("rack", ["B4", "C12", "A7", "D3"]),
        "a": n("a", [4, 12, 22, 31, 48, 60]),
        "b": n("b", [0, 1, 2, 5, 8, 9]),
        "slug": slug,
        "n4": n("n4", ["0142", "0177", "0953", "0268"]),
        "person": first1 + " " + n("p1l", LAST),
        "person2": first2 + " " + n("p2l", LAST),
    }, first1, first2


def gen_kinds(seed, key, j):
    prof = j % 10
    if prof == 1:
        return [pick(KINDS, seed, key, "single")]
    if prof == 2:
        n = 4 + H(seed, key, "n") % 4
        kinds = ["install_step", "prerequisite", "verify_step"]
        allowed = INSTALL
    elif prof == 3:
        n = 4 + H(seed, key, "n") % 3
        kinds = [DESIGN[H(seed, key, "d0") % 3], INFO[H(seed, key, "i0") % 3]]
        allowed = DESIGN + INFO
    else:
        n = 5 + H(seed, key, "n") % 8
        start = (j * 2 + seed * 4) % 9
        kinds = [KINDS[(start + i) % 9] for i in range(5)]
        allowed = KINDS
    kinds = kinds[:n]
    i = 0
    while len(kinds) < n:
        k = allowed[H(seed, key, "rk", i) % len(allowed)]
        i += 1
        if kinds.count(k) >= 8:
            continue
        kinds.append(k)
    order = sorted(range(len(kinds)), key=lambda x: H(seed, key, "sh", x))
    return [kinds[x] for x in order]


def gen_notes(seed, key, j, vals, period):
    kinds = gen_kinds(seed, key, j)
    chosen = {}
    for k in set(kinds):
        cnt = kinds.count(k)
        pool = POOLS[k]
        idxs = sorted(range(len(pool)), key=lambda i: H(seed, key, "pi", k, i))[:cnt]
        if k in ("install_step", "verify_step"):
            idxs = sorted(idxs)
        chosen[k] = list(idxs)
    ptr = {k: 0 for k in chosen}
    notes = []
    for pos, k in enumerate(kinds):
        idx = chosen[k][ptr[k]]
        ptr[k] += 1
        text = POOLS[k][idx].format(**vals)
        if period and not text.endswith("."):
            text += "."
        label = pick(CUES[k], seed, key, "lab", pos)
        notes.append((label, text, k))
    return notes


def prefixed(notes, style, seed, key, table=False):
    out = []
    for i, (label, text, k) in enumerate(notes):
        if table:
            pre = f"{i + 1:02d} | "
        elif style == "1. ":
            pre = f"{i + 1}. "
        elif style == "1) ":
            pre = f"{i + 1}) "
        else:
            pre = style
        out.append(pre + label + " " + text)
    return out


def interleave(lines, seed, key, pool, fmt=None):
    out = []
    for idx, line in enumerate(lines):
        out.append(line)
        if idx < len(lines) - 1:
            r = H(seed, key, "ch", idx) % 7
            if r in (0, 3):
                c = pick(pool, seed, key, "chp", idx)
                out.append(fmt.format(c) if fmt else c)
            elif r == 1:
                out.append("")
    return out


def build_input(layout, seed, key, name, notes, p1, p2):
    style = pick(PREFIXES, seed, key, "pre")
    weeks = 2 + H(seed, key, "wk") % 9
    if layout == 0:
        lines = prefixed(notes, style, seed, key)
        lines = interleave(lines, seed, key, CHATTER)
        first = pick(["{N} raw notes", "{N} - notes from the build review",
                      "{N} working notes before handover", "{N} install and design scratch notes"],
                     seed, key, "hd").format(N=name)
        head = [first, "Collected during the review meeting. Nothing here is final.", ""]
        tail = ["", "Still to do: tidy this up before the handover meeting."]
        return "\n".join(head + lines + tail)
    if layout == 1:
        lines = prefixed(notes, style, seed, key)
        lines = interleave(lines, seed, key, CHATTER)
        head = [f"Subject: handover notes for {name} rollout", f"Hi {p1},", "",
                f"Here are my raw notes on the {name} from this week's work. "
                "They are in the order I wrote them down, so they are mixed up.", ""]
        tail = ["", "Let me know if anything is unclear.", "Thanks,", p2.split()[0]]
        return "\n".join(head + lines + tail)
    if layout == 2:
        lines = prefixed(notes, style, seed, key)
        k = min(3, len(lines))
        base = len(lines) // k
        extra = len(lines) % k
        parts = []
        pos = 0
        for i in range(k):
            sz = base + (1 if i < extra else 0)
            parts.append(lines[pos:pos + sz])
            pos += sz
        chg = 1000 + H(seed, key, "chg") % 9000
        chan = pick(["platform", "rollout", "ops-room", "dev-chat"], seed, key, "chan")
        heads = [
            [f"=== Change ticket CHG-{chg} ===", f"System: {name}", "Summary: engineer notes, first pass"],
            [f"=== Chat paste (#{chan}) ===", "[10:42] copied from the team thread"],
            ["=== Wiki scratch page ===", "(unreviewed)"],
        ]
        out = []
        for i in range(k):
            out.extend(heads[i])
            out.extend(interleave(parts[i], seed, key + "p" + str(i), CHATTER))
            out.append("")
        out.append("--- end of packet ---")
        return "\n".join(out)
    if layout == 3:
        rows = prefixed(notes, style, seed, key, table=True)
        rows = interleave(rows, seed, key, TABLE_CHATTER, fmt="   | {}")
        head = [f"System: {name}", f"Prepared by {p1}, systems engineering", "",
                "No. | Note", "----+-----"]
        tail = ["", "(end of list)"]
        return "\n".join(head + rows + tail)
    lines = prefixed(notes, style, seed, key)
    lines = interleave(lines, seed, key, CHATTER)
    if H(seed, key, "e") % 2 == 0:
        intro = (f"{name} has been my project for about {weeks} weeks and these are my raw notes so far. "
                 "I have not sorted them, so the lines are in the order I typed them.")
    else:
        intro = (f"I have been working on the {name} for about {weeks} weeks and these are my raw notes "
                 "so far. I have not sorted them, so the lines are in the order I typed them.")
    tail = ["", "More to come once the staging test is finished."]
    return "\n".join([intro, ""] + lines + tail)


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    seen_inputs = set()
    seen_names = set()
    for j in range(args.per_task):
        layout = (j + seed) % 5
        for salt in range(100):
            key = f"{j}.{salt}"
            name = make_name(seed, key)
            if name in seen_names:
                continue
            slug = make_slug(name)
            vals, f1, f2 = make_vals(seed, key, slug)
            period = H(seed, key, "per") % 3 == 0
            notes = gen_notes(seed, key, j, vals, period)
            text = build_input(layout, seed, key, name, notes, vals["person"], vals["person2"])
            if norm(text) in seen_inputs:
                continue
            seen_inputs.add(norm(text))
            seen_names.add(name)
            facts = {"system_name": name,
                     "notes": [{"text": t, "kind": k} for (_l, t, k) in notes]}
            row = {"id": f"d-s{seed}-t285-{j:02d}", "sample_no": 285, "input": text, "facts": facts}
            print(json.dumps(row))
            break


if __name__ == "__main__":
    main()
