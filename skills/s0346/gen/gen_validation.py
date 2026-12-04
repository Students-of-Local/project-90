import argparse
import hashlib
import json
import sys

PLACES = [
    ("Grey Lantern Mills", "GLM"),
    ("Marrow Street Clinic", "MSC"),
    ("Northline Freight", "NLF"),
    ("Cedar Post Library", "CPL"),
    ("Bright Mill Credit Union", "BMC"),
    ("Larkspur Civic Hall", "LCH"),
    ("Red Oak Warehouse", "ROW"),
    ("Pellam Foods Plant", "PFP"),
    ("Sable Ridge School", "SRS"),
    ("Westford Transit Yard", "WTY"),
    ("Kinley Medical Annex", "KMA"),
    ("Orchid Bakery Works", "OBW"),
    ("Dunbar Hardware", "DHW"),
    ("Ivy Court Offices", "ICO"),
    ("Maple Bend Marina", "MBM"),
    ("Fennel Street Market", "FSM"),
    ("Cobalt Yard Depot", "CYD"),
    ("Amber Lane Studio", "ALS"),
    ("Pine Hollow Lodge", "PHL"),
    ("Rookery Print Shop", "RPS"),
]

LEADS = [
    "A. Crowe",
    "N. Pell",
    "J. Marsh",
    "S. Quill",
    "R. Voss",
    "L. Brant",
    "M. Adler",
    "T. Briggs",
]

ROLE_CODE = {
    "router": "RT",
    "switch": "SW",
    "firewall": "FW",
    "access_point": "AP",
}

ROLE_CUES = {
    "router": ["router"],
    "switch": ["switch"],
    "firewall": ["firewall"],
    "access_point": ["access point", "wireless AP"],
}

CHANGE_CUES = {
    "installed": ["installed", "newly racked"],
    "reconfigured": ["reconfigured", "config change"],
    "replaced": ["replaced", "swapped"],
    "removed": ["removed", "decommissioned"],
    "no_change": ["no change", "unchanged"],
}

DOC_CUES = {
    "has_page": ["existing page", "page on file"],
    "no_page": ["no page", "not yet documented"],
}

# The longer change cue contains the shorter one, so only the short cue is used.
PROJECT_CUES = {
    "new_installation": ["new installation", "new install"],
    "change_to_existing": ["change to existing"],
}

# Tied to the row index so every seed covers both project types, every role,
# every change type, and both wiki states, including mixed tickets.
PLANS = [
    ("new_installation", [
        ("router", "installed", "no_page"),
    ]),
    ("change_to_existing", [
        ("switch", "reconfigured", "has_page"),
        ("firewall", "replaced", "has_page"),
        ("access_point", "removed", "no_page"),
    ]),
    ("new_installation", [
        ("firewall", "installed", "no_page"),
        ("switch", "no_change", "has_page"),
    ]),
    ("change_to_existing", [
        ("access_point", "installed", "no_page"),
        ("router", "reconfigured", "has_page"),
        ("switch", "replaced", "has_page"),
        ("firewall", "removed", "has_page"),
    ]),
    ("new_installation", [
        ("switch", "installed", "no_page"),
    ]),
    ("change_to_existing", [
        ("router", "no_change", "has_page"),
        ("firewall", "reconfigured", "no_page"),
        ("access_point", "replaced", "has_page"),
    ]),
    ("new_installation", [
        ("access_point", "installed", "no_page"),
        ("router", "reconfigured", "no_page"),
        ("firewall", "removed", "has_page"),
        ("switch", "replaced", "no_page"),
    ]),
    ("change_to_existing", [
        ("firewall", "no_change", "has_page"),
        ("switch", "removed", "has_page"),
        ("router", "installed", "no_page"),
    ]),
    ("new_installation", [
        ("router", "installed", "no_page"),
        ("access_point", "installed", "no_page"),
    ]),
    ("change_to_existing", [
        ("switch", "reconfigured", "has_page"),
    ]),
]

REF_PREFIX = ["CHG", "CR", "WO", "NET"]

DAYS = [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


class Seq:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def nxt(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:4], "big")

    def pick(self, options):
        return options[self.nxt() % len(options)]


def make_date(seq):
    year = 2024 + (seq.nxt() % 3)
    month = 1 + (seq.nxt() % 12)
    dim = DAYS[month]
    if month == 2 and year % 4 == 0:
        dim = 29
    day = 1 + (seq.nxt() % dim)
    return f"{year:04d}-{month:02d}-{day:02d}"


def request_for(cue):
    if cue == "change to existing":
        return "Create or update technical documentation for this change to existing network."
    if cue == "new install":
        return "Create or update technical documentation for this new install of the network."
    return "Create or update technical documentation for this new installation of the network."


def memo(c):
    lines = [
        "NETWORK CLOSEOUT MEMO",
        f"From: {c['lead']}",
        "To: documentation desk",
        "",
        c["request"],
        f"Site on the ticket: {c['site']}",
        f"Change ticket: {c['ref']}",
        f"Work completed: {c['date']}",
        "Closet MDF rack A. Shift lead left the marked cables in place.",
        "Blue jumpers were left in the top tray.",
        "",
        "Gear log, kept in the order worked:",
    ]
    for d in c["devs"]:
        lines.append(
            f"Host {d['hostname']} / role {d['role_cue']} / address {d['ip']} / result {d['change_cue']} / wiki {d['doc_cue']}"
        )
    return "\n".join(lines)


def work_order(c):
    lines = [
        "FIELD WORK ORDER",
        f"Completed date {c['date']}",
        f"Order reference {c['ref']}",
        f"Location {c['site']}",
        "",
        c["request"],
        "Labels were checked against the faceplates before the crew left the room.",
        "",
        "Gear, from the top of the rack downward:",
    ]
    for d in c["devs"]:
        lines.append(
            f"Address {d['ip']}; host {d['hostname']}; wiki {d['doc_cue']}; kind {d['role_cue']}; work {d['change_cue']}"
        )
    return "\n".join(lines)


def email(c):
    lines = [
        f"Subject: documentation handoff {c['ref']}",
        "",
        "Hello documentation desk,",
        "",
        f"{c['lead']} closed the window on {c['date']} at {c['site']}.",
        c["request"],
        "",
        "Touched gear follows, in log order.",
    ]
    for d in c["devs"]:
        lines.append(
            f"- {d['hostname']} | {d['ip']} | {d['role_cue']} | {d['change_cue']} | {d['doc_cue']}"
        )
    lines.append("")
    lines.append("The as-built sketches are clipped to the ticket.")
    return "\n".join(lines)


def worksheet(c):
    lines = [
        "WINDOW WORKSHEET",
        f"Where: {c['site']}",
        f"When: {c['date']}",
        f"Ticket: {c['ref']}",
        c["request"],
        "Outage window was local early morning. Users were back on the LAN before opening.",
        "",
        "row | address | wiki | host | kind | work",
    ]
    for n, d in enumerate(c["devs"], 1):
        lines.append(
            f"{n} | {d['ip']} | {d['doc_cue']} | {d['hostname']} | {d['role_cue']} | {d['change_cue']}"
        )
    return "\n".join(lines)


def signoff(c):
    lines = [
        "SIGN-OFF SHEET",
        c["site"],
        f"Control {c['ref']}",
        f"Accepted {c['date']}",
        c["request"],
        "Sign-off covers the documentation set only. Billing sits on a separate form.",
        "",
    ]
    for d in c["devs"]:
        lines.append(f"unit-host: {d['hostname']}")
        lines.append(f"unit-kind: {d['role_cue']}")
        lines.append(f"unit-address: {d['ip']}")
        lines.append(f"unit-work: {d['change_cue']}")
        lines.append(f"unit-wiki: {d['doc_cue']}")
        lines.append("---")
    return "\n".join(lines)


def notes(c):
    lines = [
        f"Technician notes ({c['lead']})",
        "",
        f"{c['site']} - ticket {c['ref']} - date {c['date']}.",
        c["request"],
        "Photos of the rack front are stored with the ticket. No further floor work is open.",
        "",
    ]
    for n, d in enumerate(c["devs"], 1):
        lines.append(
            f"Note {n}. The {d['role_cue']} named {d['hostname']} uses management address {d['ip']}. "
            f"The ticket marks it {d['change_cue']}. Wiki column says {d['doc_cue']}."
        )
    return "\n".join(lines)


def desk_export(c):
    lines = [
        "desk-export",
        f"ticket={c['ref']}",
        f"date={c['date']}",
        f"site={c['site']}",
        c["request"],
        "Queue this export for the documentation desk. Do not close the parent case.",
        "---",
    ]
    for d in c["devs"]:
        lines.append(f"item {d['hostname']}")
        lines.append(f"kind={d['role_cue']}")
        lines.append(f"addr={d['ip']}")
        lines.append(f"work={d['change_cue']}")
        lines.append(f"wiki={d['doc_cue']}")
        lines.append("---")
    return "\n".join(lines)


def binder(c):
    lines = [
        "Project binder, network section",
        c["request"],
        f"{c['date']} | {c['site']} | {c['ref']}",
        "Paper copy stays in the site folder. The tab is the network section.",
        "",
        "columns: wiki, work, kind, addr, host",
    ]
    for d in c["devs"]:
        lines.append(
            f"{d['doc_cue']}, {d['change_cue']}, {d['role_cue']}, {d['ip']}, {d['hostname']}"
        )
    return "\n".join(lines)


def after_action(c):
    lines = [
        "AFTER ACTION NOTE",
        f"Crew lead {c['lead']} finished {c['ref']} on {c['date']} for {c['site']}.",
        c["request"],
        "IDF row B. Cords were dressed on the left side of the rack.",
        "",
    ]
    for d in c["devs"]:
        lines.append(
            f"{d['hostname']} => {d['ip']} => {d['doc_cue']} => {d['change_cue']} => {d['role_cue']}"
        )
    return "\n".join(lines)


def staging(c):
    lines = [
        "WIKI STAGING QUEUE",
        c["request"],
        f"Origin ticket {c['ref']}",
        f"Origin date {c['date']}",
        f"Origin site {c['site']}",
        "Labels face the cold aisle. The closet was locked at the end of the window.",
        "",
    ]
    for d in c["devs"]:
        lines.append(d["hostname"])
        lines.append(f"    wiki: {d['doc_cue']}")
        lines.append(f"    work: {d['change_cue']}")
        lines.append(f"    address: {d['ip']}")
        lines.append(f"    kind: {d['role_cue']}")
        lines.append("")
    return "\n".join(lines).rstrip()


TEMPLATES = [
    memo,
    work_order,
    email,
    worksheet,
    signoff,
    notes,
    desk_export,
    binder,
    after_action,
    staging,
]


def build_row(seed, i):
    seq = Seq(seed, 1000 + i * 40)
    slot = i % 10
    project, spec = PLANS[slot]
    place = seq.pick(PLACES)
    site = place[0]
    if seq.nxt() % 2 == 0:
        site = f"{site} Branch {2 + (seq.nxt() % 8)}"
    prefix = REF_PREFIX[i % len(REF_PREFIX)]
    ref = f"{prefix}-{30000 + i * 100 + (seq.nxt() % 100)}"
    date = make_date(seq)
    lead = seq.pick(LEADS)
    cue = seq.pick(PROJECT_CUES[project])
    devs = []
    fact_devs = []
    for j, (role, change, doc) in enumerate(spec):
        num = 10 + (i % 20) * 4 + j
        host = f"{place[1]}-{ROLE_CODE[role]}-{num:02d}"
        if seq.nxt() & 1:
            host = host.lower()
        third = 100 + (i % 50)
        fourth = 160 + j
        fifth = 100 + (seq.nxt() % 155)
        ip = f"10.{third}.{fourth}.{fifth}"
        devs.append(
            {
                "hostname": host,
                "role_cue": seq.pick(ROLE_CUES[role]),
                "ip": ip,
                "change_cue": seq.pick(CHANGE_CUES[change]),
                "doc_cue": seq.pick(DOC_CUES[doc]),
            }
        )
        fact_devs.append(
            {
                "hostname": host,
                "device_role": role,
                "ip_address": ip,
                "change_type": change,
                "doc_page": doc,
            }
        )
    text = TEMPLATES[slot](
        {
            "lead": lead,
            "request": request_for(cue),
            "site": site,
            "ref": ref,
            "date": date,
            "devs": devs,
        }
    )
    return {
        "id": f"v-t346-{i:02d}",
        "sample_no": 346,
        "input": text,
        "facts": {
            "site_name": site,
            "change_ref": ref,
            "change_date": date,
            "project_type": project,
            "devices": fact_devs,
        },
    }


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args(argv)
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
