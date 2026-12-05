import argparse
import hashlib
import json
import sys

PREFIX = ["Harbor Point", "Lakeside", "Northgate", "Cedar Ridge", "Riverbend", "Summit", "Westfield", "Pinecrest", "Bayview", "Ironwood", "Stonebridge", "Maple Court", "Eastmere", "Quarry Hill"]
KIND = ["Broadcast Center", "Arena AV Shop", "Media Center", "Production Studios", "Performing Arts Hall", "Convention Center AV", "Civic Theater", "Sports Network Facility", "University Media Lab", "Stadium Video Operations"]
LOCS = ["Studio A", "Studio B", "Edit Suite 3", "Main Hall", "Truck 2", "Control Room 1", "Stage Left", "Press Box", "Ballroom", "Podcast Booth", "Green Room", "Rehearsal Hall", "Lobby", "Camera 4", "Foyer", "Edit Suite 5"]
DEVS = ["Vision Mixer", "Line Array Amp", "Wireless Mic Rack", "Tripod Head", "Rack Fan", "Confidence Monitor", "Patch Bay", "Projector", "Audio Console", "Talkback Panel", "Replay Server", "LED Wall Processor", "Camera Control Unit", "Teleprompter", "Intercom Base Station", "Media Server", "Stage Box", "Signal Router", "Condenser Mic Kit", "Power Conditioner"]
FIRST = ["Marisol", "Ken", "Dana", "Priya", "Tom", "Lena", "Omar", "Ingrid", "Rafael", "Mei", "Callum", "Noor", "Hector", "Sasha", "Bram", "Yuki", "Teodor", "Amara", "Joss", "Farah"]
LAST = ["Vance", "Oduya", "Whitlock", "Raman", "Esperanza", "Cho", "Haddad", "Lindqvist", "Moreau", "Tanaka", "Brightwater", "Okafor", "Delgado", "Petrov", "Nakamura", "Ferreira", "Kowalczyk", "Abara", "Sutter", "Ibarra"]
NOTES = ["Flagged by the overnight crew.", "Noticed during sound check.", "Reported after load-out.", "Seen at Friday rehearsal.", "Operator asked for a second look.", "Last serviced before the spring season.", "Firmware is current.", "Cable run already checked.", "No change since last week's test.", "Logged by the day tech.", ""]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
THRESH = [500, 750, 1000, 1200, 1500, 2000, 2500, 3000, 5000]

COND_CUES = {"working": ["in service", "operating normally"], "degraded": ["intermittent", "degraded"], "failed": ["out of service", "not powering up"]}
REP_CUES = {"none": ["no repair needed", "no action"], "cleaning_adjustment": ["clean and adjust", "recalibrate"], "part_swap": ["swap part in house", "replace card or cable in house"], "vendor_service": ["send to vendor", "vendor repair"], "replace_unit": ["replace unit", "replace whole unit"]}
REQS = [
    "Please go through these, decide which repairs are major, and tell each area supervisor what they need to act on and how soon.",
    "I need to know which supervisors have to be notified about major repairs, and how urgently each one should hear about it.",
    "Sort out which of these repairs are major and draft the notice for each supervisor: who gets it, how urgent it is, and why.",
    "Work out which repairs count as major and tell me which supervisor to notify for each, and whether it is a call now or an email.",
    "Tell me, row by row, whether the repair is major and what each supervisor should be told.",
]
TYPE_BAG = ["none", "none", "cleaning_adjustment", "cleaning_adjustment", "part_swap", "part_swap", "part_swap", "vendor_service", "vendor_service", "replace_unit"]


class R:
    def __init__(self, seed, n):
        self.k = "%d-%d" % (seed, n)
        self.c = 0

    def u(self, m):
        self.c += 1
        return int(hashlib.sha256(("%s-%d" % (self.k, self.c)).encode()).hexdigest(), 16) % m

    def ch(self, seq):
        return seq[self.u(len(seq))]

    def shuffle(self, seq):
        lst = list(seq)
        for i in range(len(lst) - 1, 0, -1):
            j = self.u(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def money(v, comma, dollar):
    s = "{:,}".format(v) if comma else str(v)
    return "$" + s if dollar else s


def dd(d):
    return "1 day" if d == 1 else "%d days" % d


def gen_item(r, equip, sup, T):
    roll = r.u(12)
    if roll == 0:
        rt, cost = "part_swap", T
    elif roll == 1:
        rt = r.ch(["part_swap", "cleaning_adjustment"])
        cost = T - 10 * (1 + r.u(10))
    elif roll == 2:
        rt, cost = "part_swap", T + 10 * (1 + r.u(15))
    else:
        rt = r.ch(TYPE_BAG)
        if rt == "none":
            cost = 0
        elif rt == "cleaning_adjustment":
            cost = 10 * (4 + r.u(57))
        elif rt == "part_swap":
            cost = 50 * (3 + r.u(70))
        elif rt == "vendor_service":
            cost = 50 * (6 + r.u(180))
        else:
            cost = 100 * (3 + r.u(100))
    if rt == "none":
        cond = "working"
    elif rt == "cleaning_adjustment":
        cond = r.ch(["working", "degraded"])
    elif rt == "part_swap":
        cond = r.ch(["degraded", "failed", "working", "degraded"])
    else:
        cond = r.ch(["failed", "degraded", "failed"])
    p = r.u(100)
    if p < 12:
        days = 0
    elif p < 40:
        days = 1 + r.u(4)
    elif p < 75:
        days = 5 + r.u(10)
    else:
        days = 15 + r.u(31)
    return {"equipment": equip, "supervisor": sup, "condition": cond, "repair_type": rt, "estimated_cost": cost, "days_until_needed": days}


def make_names(r, n):
    pairs = []
    seen = set()
    while len(pairs) < n:
        e = r.ch(LOCS) + " " + r.ch(DEVS)
        if e not in seen:
            seen.add(e)
            pairs.append(e)
    return pairs


def make_people(r, k):
    firsts = r.shuffle(FIRST)
    lasts = r.shuffle(LAST)
    people = [firsts[i] + " " + lasts[i] for i in range(len(firsts))]
    return people[:k], people[10:]


def rule_text(r, ts):
    v = r.u(4)
    if v == 0:
        return "Major-repair rule: any repair with an estimate of %s or more is major. A vendor service call or a unit replacement is major whatever the estimate. Everything else is minor." % ts
    if v == 1:
        return "Per facility policy, an estimate at or above %s counts as a major repair, and so does any job that goes to an outside vendor or ends in swapping out the whole unit. Anything else is minor." % ts
    if v == 2:
        return "Our ceiling for minor repairs is just under %s: an estimate of %s or more is a major repair. Vendor jobs and unit replacements are always major." % (ts, ts)
    return "Major repair means the estimate reaches the %s limit or goes past it, or the fix is a vendor job or a unit replacement. Otherwise treat it as minor." % ts


def render(r, layout, facts, ctx):
    fac = facts["facility"]
    items = facts["items"]
    comma, dollar = ctx["comma"], ctx["dollar"]
    ts = money(facts["major_threshold"], comma, dollar) + ("" if dollar else " dollars")
    rule = rule_text(r, ts)
    req = r.ch(REQS)
    date = ctx["date"]
    tech = ctx["tech"]
    cuec = ctx["cond"]
    cuer = ctx["rep"]
    tags = ctx["tags"]
    notes = ctx["notes"]

    def cost(i, prose):
        v = items[i]["estimated_cost"]
        s = money(v, comma, dollar)
        if prose and not dollar:
            s += " dollars"
        return s

    if layout == 0:
        labels = {
            "equipment": r.ch(["Equipment", "Item", "Gear", "Device"]),
            "supervisor": r.ch(["Area supervisor", "Supervisor", "Sup.", "Area sup."]),
            "condition": r.ch(["Condition", "Status", "State", "Current condition"]),
            "repair": r.ch(["Repair needed", "Tech recommendation", "Planned repair", "Repair type", "Action"]),
            "cost": r.ch(["Est. cost", "Estimate", "Cost est.", "Repair est."] + ([] if dollar else ["Quote (USD)", "Est. repair $"])),
            "days": r.ch(["Days to next booking", "Next booking (days)", "Days until booked", "Days to booking", "Booked in (days)"]),
        }
        order = r.shuffle(["equipment", "supervisor", "condition", "repair", "cost", "days"])
        tagcol = r.u(3)
        with_note = r.u(2) == 0
        cols = list(order)
        if tagcol == 0:
            cols = ["tag"] + cols
        elif tagcol == 1:
            cols = cols + ["tag"]
        if with_note:
            cols = cols + ["note"]
        labels["tag"] = r.ch(["Asset", "Tag", "Asset tag"])
        labels["note"] = r.ch(["Tech note", "Remarks", "Notes"])
        sepk = r.u(3)

        def row(cells):
            if sepk == 0:
                return "| " + " | ".join(cells) + " |"
            if sepk == 1:
                return "\t".join(cells)
            return " ; ".join(cells)

        lines = [row([labels[c] for c in cols])]
        for i, it in enumerate(items):
            cells = []
            for c in cols:
                if c == "tag":
                    cells.append(tags[i])
                elif c == "note":
                    cells.append(notes[i] if notes[i] else "-")
                elif c == "equipment":
                    cells.append(it["equipment"])
                elif c == "supervisor":
                    cells.append(it["supervisor"])
                elif c == "condition":
                    cells.append(cuec[i])
                elif c == "repair":
                    cells.append(cuer[i])
                elif c == "cost":
                    cells.append(cost(i, False))
                else:
                    cells.append(str(it["days_until_needed"]))
            lines.append(row(cells))
        table = "\n".join(lines)
        hv = r.u(3)
        if hv == 0:
            head = "%s\nEquipment fault log, %s" % (fac, date)
        elif hv == 1:
            head = "Equipment fault log, %s, %s" % (date, fac)
        else:
            head = "Prepared by %s for the %s AV crew (%s)." % (tech, fac, date)
        footer = r.ch(["Days are calendar days from the log date to the next booking of the equipment.", "Booking days are counted from the log date; 0 means booked today."])
        if r.u(2) == 0:
            return "%s\n\n%s\n\n%s\n\n%s" % (head, req, rule, table + "\n\n" + footer)
        return "%s\n\n%s\n\n%s\n\n%s\n\n%s" % (head, rule, table, footer, req)

    if layout == 1:
        iv = r.u(3)
        if iv == 0:
            intro = "%s tech desk notes, %s. %s %s" % (fac, date, rule, req)
        elif iv == 1:
            intro = "Tech desk notes for the %s crew, written %s by %s. %s\n\n%s" % (fac, date, tech, req, rule)
        else:
            intro = "%s here. Going through this week's gear at %s (%s). %s" % (tech, fac, date, rule)
        paras = []
        for i, it in enumerate(items):
            t = r.u(4)
            e, s, d = it["equipment"], it["supervisor"], dd(it["days_until_needed"])
            c, p, m, nt = cuec[i], cuer[i], cost(i, True), notes[i]
            if t == 0:
                x = "%s (asset %s): the unit is currently %s. The tech's call is %s. Estimate %s; next booking in %s. Area supervisor is %s. %s" % (e, tags[i], c, p, m, d, s, nt)
            elif t == 1:
                x = "%s oversees the area for %s (%s). It is %s, and the plan is: %s. We estimate %s and it is next booked in %s. %s" % (s, e, tags[i], c, p, m, d, nt)
            elif t == 2:
                x = "For %s, %s is the supervisor. Status: %s. Recommended: %s, estimated at %s. It goes back on the schedule in %s. %s" % (e, s, c, p, m, d, nt)
            else:
                x = "Next up, %s. Condition %s; action %s; roughly %s all in; booked in %s; area supervisor %s. %s" % (e, c, p, m, d, s, nt)
            paras.append(x.strip())
        out = intro + "\n\n" + "\n\n".join(paras)
        if iv == 0 and r.u(2) == 0:
            out += "\n\nThanks, %s" % tech
        return out

    # packet
    split = r.u(2) == 0
    ops = ctx["ops"]
    if r.u(2) == 0:
        first = "%s repair packet, %s. Four short documents follow." % (fac, date)
        memo = "1. Memo from operations\nFrom: %s, Operations Manager. Re: major repairs this week. %s %s" % (ops, rule, req)
    else:
        first = ""
        memo = "1. Memo from operations\nFrom: %s, Operations Manager, to the AV crew at %s (%s). %s %s" % (ops, fac, date, rule, req)
    tl = []
    for i, it in enumerate(items):
        t = r.u(2)
        e = it["equipment"]
        tail = "" if split else " Next booking in %s." % dd(it["days_until_needed"])
        if t == 0:
            x = "Ticket %s: %s. %s found it %s. Tech plan: %s. Estimate %s. %s%s" % (ctx["tids"][i], e, tech, cuec[i], cuer[i], cost(i, True), notes[i], tail)
        else:
            x = "%s opened ticket %s on %s: currently %s. Recommended: %s, estimated at %s. %s%s" % (tech, ctx["tids"][i], e, cuec[i], cuer[i], cost(i, True), notes[i], tail)
        tl.append(" ".join(x.split()))
    tickets = "2. Technician tickets\n" + "\n".join(tl)
    docs = [memo, tickets]
    if split:
        bk = "; ".join("%s is next booked in %s" % (it["equipment"], dd(it["days_until_needed"])) for it in items)
        docs.append("3. Booking calendar extract\nCounted in calendar days from the log date: %s." % bk)
    groups = []
    gm = {}
    for it in items:
        if it["supervisor"] not in gm:
            gm[it["supervisor"]] = []
            groups.append(it["supervisor"])
        gm[it["supervisor"]].append(it["equipment"])
    parts = []
    for g in groups:
        eq = gm[g]
        if len(eq) == 1:
            lst = eq[0]
        else:
            lst = ", ".join(eq[:-1]) + " and " + eq[-1]
        parts.append("%s covers %s" % (g, lst))
    docs.append("%d. Area assignments\n%s." % (len(docs) + 1, "; ".join(parts)))
    body = "\n\n---\n\n".join(docs)
    return (first + "\n\n" + body) if first else body


def build(seed, idx):
    r = R(seed, idx)
    layout = (idx + seed) % 3
    sizes = [4, 6, 3, 8, 5, 12, 2, 7, 10, 1]
    n = sizes[(idx * 3 + seed * 7) % 10]
    fac = r.ch(PREFIX) + " " + r.ch(KIND)
    T = r.ch(THRESH)
    k = min(n, 1 + r.u(4))
    sups, others = make_people(r, k)
    names = make_names(r, n)
    items = []
    for i in range(n):
        items.append(gen_item(r, names[i], sups[i % k] if i < k else r.ch(sups), T))
    if n >= 3 and not any(it["estimated_cost"] == T for it in items) and r.u(2) == 0:
        j = r.u(n)
        items[j]["repair_type"] = "part_swap"
        items[j]["estimated_cost"] = T
        if items[j]["condition"] == "working" and r.u(2) == 0:
            items[j]["condition"] = "degraded"
    r.shuffle(items)
    items = r.shuffle(items)
    facts = {"facility": fac, "major_threshold": T, "items": items}
    ctx = {
        "comma": r.u(2) == 0,
        "dollar": r.u(3) > 0,
        "date": r.ch(["%d %s 2025", "%s %d, 2025"]) if False else None,
        "tech": others[r.u(len(others))],
        "ops": others[r.u(len(others))],
        "tags": ["AV-%04d" % (1000 + r.u(9000)) for _ in items],
        "tids": ["T-%d" % (1000 + r.u(9000)) for _ in items],
        "notes": [r.ch(NOTES) for _ in items],
        "cond": [r.ch(COND_CUES[it["condition"]]) for it in items],
        "rep": [r.ch(REP_CUES[it["repair_type"]]) for it in items],
    }
    mo = r.ch(MONTHS)
    day = 1 + r.u(28)
    ctx["date"] = ("%d %s 2025" % (day, mo)) if r.u(2) == 0 else ("%s %d, 2025" % (mo, day))
    text = render(r, layout, facts, ctx)
    return {"id": "d-s%d-t719-%02d" % (seed, idx), "sample_no": 719, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row = build(a.seed, i)
            row["input"] += " " * 0 + "\nLog ref %d." % (bump + 1)
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
