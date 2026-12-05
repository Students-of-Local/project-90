import argparse
import hashlib
import json
import datetime

ASSERT = ["location", "quantity", "date", "affiliation"]
CUES = {
    "location": ["located at", "observed at"],
    "quantity": ["count of", "holding"],
    "date": ["occurred on", "dated"],
    "affiliation": ["linked to", "operated by"],
}
RATINGS = ["reliable", "probably_reliable", "doubtful"]
RATING_TEXT = {
    "reliable": ["Reporting source rated reliable by the originating desk.",
                 "Assessment: source rated reliable on prior reporting."],
    "probably_reliable": ["Reporting source is probably reliable.",
                          "Assessment: probably reliable, limited track record."],
    "doubtful": ["Reporting source is doubtful; no prior history on file.",
                 "Assessment: questionable, access to the area unclear."],
}
SUBJECTS = ["Harbor Supply Co", "Kestrel Freight Ltd", "Marlin Star", "Northgate Depot",
            "Alder Haulage", "Tidewater Cold Storage", "Brightwell Logistics",
            "Cobalt Ridge Quarry", "Sable Air Cargo", "Orchard Lane Warehouse",
            "Vantor Shipping", "Greywater Terminal", "Pinecrest Motors", "Halcyon Trading",
            "Redfern Marine", "Ironbridge Depot", "Lumen Parcel Service", "Stonehaven Transport",
            "Westmark Chemicals", "Delta Nine Convoy", "Falcon Mill", "Corvin Dockworks"]
LOCS = ["Pier 9", "Dock 4", "Gate 12 Yard", "Bay 3 Warehouse", "Berth 22", "Terminal B",
        "Lot 17", "Platform 6", "Hangar 5", "Siding 8", "Route 40 checkpoint", "Slip 31"]
UNITS = ["containers", "pallets", "crates", "trucks", "drums", "vehicles"]
ORGS = ["Veltrin Holdings", "Marrow Bay Syndicate", "Calder Consortium", "Nuvik Trading House",
        "Aurelian Fisheries", "Brask Logistics Union", "Tessaly Imports", "Dunmore Cooperative",
        "Kiran Maritime", "Ashgrove Partners"]
SOURCES = ["Harbor Camera 4", "Port Manifest Extract", "Customs Registry Extract", "OSINT Feed 12",
           "Gate Sensor Log 7", "Rail Yard Telemetry", "Corporate Registry Extract",
           "Satellite Pass 31", "Local Press Digest", "Fuel Depot Ledger", "AIS Vessel Tracker",
           "Border Crossing Log"]
DESKS = ["Coastal Watch Desk", "Border Analysis Cell", "Logistics Threat Desk", "Port Security Cell",
         "Regional Fusion Desk"]
KINDS = ["sensor log", "open-source report", "registry extract", "shipping ledger"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
TASKS = ["Task: validate each claim against the independent records below.",
         "Request: check the claims against the other sources and report which ones hold up.",
         None]
CH = [("Claim", "Subject", "Assertion", "Stated value", "Para"),
      ("Ref", "Entity", "Basis", "Value as reported", "Section"),
      ("ID", "Subject", "Type", "Reported value", "Pg")]
SH = [("Source", "Subject", "Assertion", "Observed value", "Log batch"),
      ("Feed", "Entity", "Type", "Recorded value", "Ref"),
      ("Record", "Subject", "Basis", "Value logged", "Seq")]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def u(self, m):
        self.i += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.u(len(lst))]

    def sample(self, lst, k):
        pool = list(lst)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.u(len(pool))))
        return out


def make_spec(r, a):
    if a == "location":
        return r.pick(LOCS)
    if a == "affiliation":
        return r.pick(ORGS)
    if a == "quantity":
        t = r.u(10)
        if t < 5:
            num = 2 + r.u(98)
        elif t < 8:
            num = 100 + r.u(900)
        else:
            num = 1000 + r.u(9000)
        return (num, r.pick(UNITS))
    return datetime.date(2023, 1, 1) + datetime.timedelta(days=r.u(700))


def alt_spec(r, a, spec):
    if a == "location":
        return r.pick([x for x in LOCS if x != spec])
    if a == "affiliation":
        return r.pick([x for x in ORGS if x != spec])
    if a == "quantity":
        num, unit = spec
        d = 1 + r.u(max(2, num // 4))
        alt = num - d if r.u(2) == 0 else num + d
        if alt < 1:
            alt = num + d
        return (alt, unit)
    d = 1 + r.u(20)
    if r.u(2) == 0:
        d = -d
    return spec + datetime.timedelta(days=d)


def render(a, spec, comma, dfmt):
    if a in ("location", "affiliation"):
        return spec
    if a == "quantity":
        num, unit = spec
        s = f"{num:,}" if (comma and num >= 1000) else str(num)
        return f"{s} {unit}"
    if dfmt == 0:
        return f"{spec.year}-{spec.month:02d}-{spec.day:02d}"
    if dfmt == 1:
        return f"{spec.day} {MONTHS[spec.month - 1]} {spec.year}"
    return f"{spec.day} {MONTHS[spec.month - 1][:3]} {spec.year}"


def phrase(a, s, v, c):
    if a == "location":
        return f"{s} was located at {v}" if c == 0 else f"{s} was observed at {v}"
    if a == "quantity":
        return f"{s} showed a count of {v}" if c == 0 else f"{s} was holding {v}"
    if a == "date":
        return (f"the activity of {s} occurred on {v}" if c == 0
                else f"the paperwork for {s} was dated {v}")
    return f"{s} is linked to {v}" if c == 0 else f"{s} is operated by {v}"


def build(seed, n):
    r = R(seed, n)
    layout = (n + seed) % 3
    first_id = r.u(2) == 0
    comma = r.u(2) == 0
    dfmt = r.u(3)
    rating = RATINGS[(n + 2 * seed + r.u(2)) % 3]
    st = r.u(3)
    if st == 0:
        rid = f"IR-{1000 + r.u(9000)}"
    elif st == 1:
        rid = f"INTREP-{r.u(10000):04d}"
    else:
        rid = f"SR-{23 + r.u(3)}-{100 + r.u(900)}"
    cpre = r.pick(["C", "CL-", "A"])
    desk = r.pick(DESKS)

    k = 3 + r.u(4)
    m = 2 + r.u(3)
    subs = r.sample(SUBJECTS, m + 2)
    pairs = [(s, a) for s in subs[:m] for a in ASSERT]
    keys = r.sample(pairs, k)
    keyset = set(keys)
    claims = []
    for i, (s, a) in enumerate(keys):
        spec = make_spec(r, a)
        claims.append({"cid": f"{cpre}{i + 1}", "s": s, "a": a, "spec": spec,
                       "v": render(a, spec, comma, dfmt), "c": r.u(2)})

    nsrc = 2 + r.u(3)
    snames = r.sample(SOURCES, nsrc)
    obs = [[] for _ in range(nsrc)]
    seen = [set() for _ in range(nsrc)]

    def add_obs(si, s, a, spec):
        if (s, a) in seen[si]:
            return False
        seen[si].add((s, a))
        obs[si].append({"s": s, "a": a, "v": render(a, spec, comma, dfmt), "c": r.u(2)})
        return True

    profile = r.u(3)
    th = [(75, 85), (40, 70), (15, 55)][profile]
    for cl in claims:
        x = r.u(100)
        if x < th[0]:
            for si in r.sample(range(nsrc), 1 + r.u(2)):
                add_obs(si, cl["s"], cl["a"], cl["spec"])
        elif x < th[1]:
            for si in r.sample(range(nsrc), 1 + r.u(2)):
                add_obs(si, cl["s"], cl["a"], alt_spec(r, cl["a"], cl["spec"]))
        else:
            if r.u(10) < 7:
                if r.u(2) == 0:
                    others = [a2 for a2 in ASSERT if (cl["s"], a2) not in keyset]
                    if others:
                        a2 = r.pick(others)
                        add_obs(r.u(nsrc), cl["s"], a2, make_spec(r, a2))
                        continue
                s2 = subs[m + r.u(2)]
                add_obs(r.u(nsrc), s2, cl["a"], make_spec(r, cl["a"]))
    for si in range(nsrc):
        tries = 0
        while not obs[si] and tries < 10:
            a2 = r.pick(ASSERT)
            add_obs(si, subs[m + r.u(2)], a2, make_spec(r, a2))
            tries += 1
        lst = obs[si]
        for i in range(len(lst) - 1, 0, -1):
            j = r.u(i + 1)
            lst[i], lst[j] = lst[j], lst[i]

    rtext = r.pick(RATING_TEXT[rating])
    task = r.pick(TASKS)
    lines = []

    if layout == 0:
        ch = r.pick(CH)
        sh = r.pick(SH)
        perm = r.sample(range(5), 5)
        rl = r.pick(["report", "ref", "report no."])
        if first_id:
            lines.append(f"{rid} | {desk} | claims register")
        else:
            lines.append(f"Claims register, {desk}, {rl} {rid}")
        lines.append(rtext)
        if task:
            lines.append(task)
        lines.append("")
        lines.append("Claims as reported:")
        lines.append(" | ".join(ch[i] for i in perm))
        for cl in claims:
            cells = [cl["cid"], cl["s"], CUES[cl["a"]][cl["c"]], cl["v"], f"para {1 + r.u(8)}"]
            lines.append(" | ".join(cells[i] for i in perm))
        lines.append("")
        lines.append("Independent source log:")
        lines.append(" | ".join(sh[i] for i in perm))
        for si in range(nsrc):
            for o in obs[si]:
                cells = [snames[si], o["s"], CUES[o["a"]][o["c"]], o["v"],
                         f"B{1 + r.u(9)}-{r.u(90):02d}"]
                lines.append(" | ".join(cells[i] for i in perm))
        lines.append("")
        lines.append("Analyst: compare each claim with the log above before release.")
    elif layout == 1:
        if first_id:
            lines.append(f"{rid} was filed by the {desk} this week and carries {k} claims. {rtext}")
        else:
            lines.append(f"The {desk} filed report {rid} this week, carrying {k} claims. {rtext}")
        parts = []
        for cl in claims:
            parts.append(f"Claim {cl['cid']} says that {phrase(cl['a'], cl['s'], cl['v'], cl['c'])}.")
        lines.append(" ".join(parts))
        lines.append("")
        sp = []
        for si in range(nsrc):
            ph = [phrase(o["a"], o["s"], o["v"], o["c"]) for o in obs[si]]
            sp.append(f"{snames[si]} reports that " + "; and that ".join(ph) + ".")
        lines.append("Independent records on file: " + " ".join(sp))
        lines.append("")
        lines.append(task if task else "Please validate the report against these records.")
    else:
        if first_id:
            lines.append(f"{rid} INTELLIGENCE REPORT")
        else:
            lines.append(f"INTELLIGENCE REPORT {rid}")
        lines.append(f"From: {desk}")
        lines.append("Handling: limited distribution")
        lines.append(f"Reliability: {rtext}")
        lines.append("Claims:")
        for cl in claims:
            lines.append(f"  - {cl['cid']} {cl['s']}: {CUES[cl['a']][cl['c']]} {cl['v']}")
        for si in range(nsrc):
            lines.append("---")
            lines.append(f"SOURCE RECORD {si + 1}: {snames[si]}")
            lines.append(f"Type: {r.pick(KINDS)}; retrieval ref RT-{r.u(9000) + 1000}")
            lines.append("Entries:")
            for o in obs[si]:
                lines.append(f"  - {o['s']}: {CUES[o['a']][o['c']]} {o['v']}")
        lines.append("---")
        lines.append("COVER NOTE")
        lines.append(task if task else "Please validate the report against the source records above.")

    facts = {
        "report_id": rid,
        "rating_cue": rating,
        "claims": [{"claim_id": c["cid"], "subject": c["s"], "assertion": c["a"],
                    "stated_value": c["v"]} for c in claims],
        "sources": [{"source_name": snames[i],
                     "observations": [{"subject": o["s"], "assertion": o["a"],
                                       "observed_value": o["v"]} for o in obs[i]]}
                    for i in range(nsrc)],
    }
    return {"id": f"d-s{seed}-t894-{n:02d}", "sample_no": 894,
            "input": "\n".join(lines), "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n)))


if __name__ == "__main__":
    main()
