import argparse
import hashlib
import json

FIRST = ["Harbor", "Quillon", "Cedar", "Falcon", "Mistral", "Orchid", "Tamarind", "Juniper", "Pelican-Core", "Brindle", "Saffron", "Lumen", "OPS", "Granite"]
MIDDLE = ["Billing", "Depot", "Ledger", "Dispatch", "Booking", "Inventory", "Fleet", "Claims", "Roster", "Telemetry", "Order"]
LAST = ["Portal", "Tracker", "Gateway", "Hub", "Console", "Registry", "Relay", "Planner", "Engine"]
COMPONENTS = ["Auth Gateway", "db-02", "Label Printer", "Scanner Hub", "web-01", "cache-node-3", "Queue Broker", "Report Service", "LDAP Proxy", "app-srv-04", "Batch Scheduler", "Edge Router", "storage-07", "File Mover", "api-gw-2"]
PEOPLE = ["Dana", "Marek", "Priya", "Tomas", "Lena", "Ravi", "Ines", "Oskar", "Mira", "Joao"]
RELEASES = ["3.2.0", "1.8", "v2.4", "2024.3", "7.0.1-rc2", "5.11", "0.9.4", "v4.0", "12.1", "2.7.3"]
PREFIX = ["N", "A", "B", "H", "T", "W", "S"]

REQ = [
    "Service must keep p95 response time under {n} ms at peak load.",
    "Sessions must expire after {n} minutes of inactivity.",
    "The host shall retain audit records for {n} days.",
    "Stated design limit is {n} concurrent sessions per node.",
    "All traffic shall use TLS 1.2 or later between tiers.",
    "Backups must complete inside a {n} minute window.",
    "The module shall reject payloads larger than {n} KB.",
    "Hard design limit of {n} open connections per pool.",
    "Failover must finish in under {n} seconds.",
]
INST = [
    "First, install the agent package from the internal mirror.",
    "Then run the bootstrap script as root on this host.",
    "Next, copy the config template into /etc/app/conf.d/ and edit the hostname.",
    "After reboot, run the schema migration script with the --apply flag.",
    "Step: install the runtime dependencies listed in the build sheet.",
    "Before starting, copy the TLS bundle to /opt/certs/ on every node.",
    "Then install the monitoring plugin and restart the service.",
    "Last, run the smoke test script and check the exit code.",
    "Next, copy the license file to the shared directory.",
]
REM = [
    "Heads-up, known issue: the nightly export occasionally times out on slow disks.",
    "FYI the vendor patched the storage driver last quarter.",
    "Kept here for reference: staging has {n} nodes.",
    "Tracked as a known issue, log rotation lags under heavy load.",
    "FYI: the old cron job still exists on the legacy host but is disabled.",
    "Noted for reference, the cluster was resized to {n} nodes in March.",
    "Minor known issue: the dashboard shows stale totals for a few seconds.",
    "FYI, the on-call rota changes every {n} weeks.",
    "Listed for reference, the vendor support line is staffed on weekdays only.",
]
POOLS = {"requirement": REQ, "install_action": INST, "operational_remark": REM}
SCEN = [
    ["requirement", "install_action", "operational_remark"],
    ["requirement", "install_action", "operational_remark"],
    ["install_action", "operational_remark"],
    ["requirement", "operational_remark"],
    ["requirement", "install_action"],
    ["requirement", "install_action", "operational_remark"],
    ["requirement"],
    ["requirement", "install_action", "operational_remark"],
    ["operational_remark"],
    ["install_action"],
]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, m):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        self.c += 1
        return int(h[:12], 16) % m

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def shuffled(self, lst):
        keyed = [(self.int(100000), i) for i in range(len(lst))]
        keyed.sort()
        return [lst[i] for _, i in keyed]


def date(r):
    return "2024-%02d-%02d" % (1 + r.int(12), 1 + r.int(28))


def num(r):
    v = r.pick([50, 120, 300, 45, 1500, 2000, 12000, 800, 15, 90])
    if v >= 1000 and r.int(2):
        return "{:,}".format(v)
    return str(v)


def make_name(r):
    k = r.int(3)
    if k == 0:
        return r.pick(FIRST) + " " + r.pick(LAST)
    if k == 1:
        return r.pick(FIRST) + " " + r.pick(MIDDLE) + " " + r.pick(LAST)
    return r.pick(FIRST) + " " + r.pick(MIDDLE)


def header(form, name, rel):
    if form == 0:
        return f"{name} - release {rel}"
    if form == 1:
        return f"Handover notes for {name}, release {rel}"
    if form == 2:
        return f"System: {name} | release {rel}"
    return f"Working notes - {name} (release {rel})"


def gen_row(seed, n):
    r = R(seed, n)
    name = make_name(r)
    rel = r.pick(RELEASES)
    scen = SCEN[(n + 3 * seed) % 10]
    nent = 4 + r.int(7)
    kinds = list(scen)
    while len(kinds) < nent:
        kinds.append(scen[r.int(len(scen))])
    kinds = r.shuffled(kinds)
    # sequence numbers
    mult = 5 if r.int(2) else 1
    cur = (1 + r.int(8)) * mult
    seqs = []
    for _ in range(nent):
        seqs.append(cur)
        cur += (1 + r.int(6)) * mult
    seqs = r.shuffled(seqs)
    # ids
    pre = r.pick(PREFIX)
    idnums = list(range(1, nent + 1))
    if r.int(3) == 0:
        idnums = r.shuffled(idnums)
    counters = {}
    offs = {k: r.int(9) for k in POOLS}
    sp = " " * (1 + r.int(2))
    bullet = "- " if r.int(3) == 0 else ""
    trails = ["", "", "", " (ticket CHG-%d)" % (1000 + r.int(8000)), " -- confirmed with ops", " TBC", " (per %s)" % r.pick(PEOPLE), " [ref wiki p.%d]" % (1 + r.int(60))]
    entries = []
    lines = []
    for i in range(nent):
        k = kinds[i]
        pool = POOLS[k]
        idx = (offs[k] + counters.get(k, 0)) % len(pool)
        counters[k] = counters.get(k, 0) + 1
        sent = pool[idx].format(n=num(r)) if "{n}" in pool[idx] else pool[idx]
        comp = r.pick(COMPONENTS)
        eid = "%s-%02d" % (pre, idnums[i])
        entries.append({"entry_id": eid, "component": comp, "seq": seqs[i], "note_kind": k})
        trail = r.pick(trails)
        lines.append(f"{bullet}seq {seqs[i]} |{sp}{eid} |{sp}{comp}:{sp}{sent}{trail}")
    body = "\n".join(lines)
    p = r.pick(PEOPLE)
    p2 = r.pick(PEOPLE)
    ref = "HO-%d%02d" % (seed, n)
    d = date(r)
    layout = r.int(3)
    hform = r.int(4)
    metas = [
        "Scope: %d hosts in staging, cutover window Saturday 02:00-04:00" % (2 + r.int(14)),
        "Data volume: about %s rows per night" % num(r),
        "Environment: staging first, then production",
        "Contact: %s on the platform team channel" % p2,
    ]
    if layout == 0:
        parts = [header(hform, name, rel), f"Prepared by {p} on {d} | ref {ref}"]
        for m in r.shuffled(metas)[: r.int(3)]:
            parts.append(m)
        parts.append("")
        parts.append(body)
        text = "\n".join(parts)
    elif layout == 1:
        if r.int(2):
            intro = (f"Hi {r.pick(PEOPLE)}, these are my working notes for the {name} system, release {rel}, "
                     f"written before my leave starting {d}. The seq number is the number I gave each note. Ref {ref}.")
        else:
            intro = (f"{name}, release {rel}: handover notes from {p}, ref {ref}, dated {d}. "
                     f"Seq is the number I gave each note, and {nent} notes follow.")
        outro = f"Thanks, {p}. Ping me if anything is unclear; the staging box has {2 + r.int(14)} hosts."
        text = intro + "\n\n" + body + "\n\n" + outro
    else:
        text = (
            "--- Cover note ---\n"
            f"To: platform team\nFrom: {p}\nSubject: handover, ref {ref}\n"
            f"Notes for one system are attached below. Date {d}.\n\n"
            "--- Working notes ---\n"
            + header(hform, name, rel) + "\n"
            + body + "\n\n"
            "--- Ticket log ---\n"
            f"CHG-{1000 + r.int(8000)} opened {date(r)}; CHG-{1000 + r.int(8000)} closed {date(r)}\n\n"
            "--- Sign-off ---\n"
            f"Reviewed by {p2} on {date(r)}"
        )
    facts = {"system_name": name, "release": rel, "entries": entries}
    return {"id": f"d-s{seed}-t285-{n:02d}", "sample_no": 285, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = gen_row(a.seed, n)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row["input"] += "\nNote %d" % bump
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
