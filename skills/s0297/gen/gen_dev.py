import argparse
import hashlib
import json

SYSTEMS = ["Checkout service", "Order search", "Staff wiki", "Mobile app", "Image CDN", "Login page",
    "Payment gateway", "Product catalog", "Customer chat widget", "Admin dashboard", "Email relay",
    "Search API", "Account settings page", "Inventory sync job", "HR portal", "Reporting database",
    "Coupon engine", "Shipping calculator", "Help center", "Wishlist feature", "Build server",
    "Session store", "Billing page", "Store locator", "Password reset flow", "Staff VPN gateway",
    "Review widget", "Newsletter signup", "Returns form", "Ticketing desk"]

FIRST = ["Harbor", "Quillon", "Maple", "Northgate", "Brightwell", "Cedar", "Larkspur", "Tidewater",
    "Ironbridge", "Willow", "Fenwick", "Alder", "Summit", "Redfern"]
MID = ["Supply", "Depot", "Outfitters", "Books", "Garden", "Hardware", "Foods", "Textile", "Pet", "Music"]
SUFFIX = ["Co Portal", "Store", "Shop", "Portal", "Marketplace", "Online", "Co Store", "Hub"]

CUES = {
    "incident_open": ["Investigating", "open incident", "ongoing"],
    "incident_resolved": ["Resolved", "fix confirmed"],
    "planned_change": ["Scheduled change", "planned maintenance"],
    "released_update": ["Deployed", "released to production"],
}
AUD = {"public": ["customer-facing", "public site"], "internal": ["internal only", "staff tools"]}
IMP = {"outage": ["full outage", "site down"], "degraded": ["degraded", "slow responses"],
       "none": ["no user impact", "no disruption"]}
PREFIX = {"incident_open": ["INC", "PRB", "OPS"], "incident_resolved": ["INC", "PRB", "OPS"],
          "planned_change": ["CHG", "MNT"], "released_update": ["REL", "DEP"]}
KINDS = ["incident_open", "incident_resolved", "planned_change", "released_update"]
OWNERS = ["Platform team", "Web ops", "Storefront squad", "Network group", "Data team", "App support"]
NOTES = ["Owner: Platform team.", "Raised by the helpdesk.", "Vendor case 5531 linked.",
    "Runbook page 12 applies.", "Reviewed at the Monday ops call.", "Logged by the night shift.",
    "Linked to monitoring alert 7781.", "Contact is on the web ops rota.", "Reference sheet v3 attached."]
LABELS = {
    "ticket": ["Ticket", "Ref", "ID", "Case"],
    "system": ["System", "Service", "Application", "Sys"],
    "kind": ["Status", "State", "Stage"],
    "audience": ["Audience", "Exposure", "Visibility"],
    "impact": ["Impact", "User effect", "Effect"],
}


def H(*parts):
    s = "-".join(str(p) for p in parts)
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(lst, *k):
    return lst[H(*k) % len(lst)]


def make_site(seed, i, salt):
    f = pick(FIRST, seed, i, salt, "f")
    parts = [f]
    if H(seed, i, salt, "m") % 3 != 0:
        parts.append(pick(MID, seed, i, salt, "m2"))
    parts.append(pick(SUFFIX, seed, i, salt, "s"))
    return " ".join(parts)


def make_entries(seed, i, salt):
    n = 3 + H(seed, i, salt, "n") % 5
    off = H(seed, i, salt, "off") % 4
    systems = []
    k = 0
    while len(systems) < n:
        s = pick(SYSTEMS, seed, i, salt, "sys", k)
        k += 1
        if s not in systems:
            systems.append(s)
    entries = []
    used = set()
    for j in range(n):
        if j < 4:
            kind = KINDS[(off + j) % 4]
        else:
            kind = pick(KINDS, seed, i, salt, "k", j)
        aud = pick(["public", "internal"], seed, i, salt, "a", j)
        imp = pick(["outage", "degraded", "none", "degraded", "none"], seed, i, salt, "i", j)
        pre = pick(PREFIX[kind], seed, i, salt, "p", j)
        t = 0
        while True:
            digits = 2 + H(seed, i, salt, "d", j, t) % 3
            num = 10 + H(seed, i, salt, "num", j, t) % (10 ** digits)
            tid = "%s-%d" % (pre, num)
            t += 1
            if tid not in used:
                used.add(tid)
                break
        entries.append({"ticket": tid, "system": systems[j], "kind": kind, "audience": aud, "impact": imp})
    # shuffle lightly by hash order
    entries.sort(key=lambda e: H(seed, i, salt, "ord", e["ticket"]))
    return entries


def cue_for(e, field, seed, i, j):
    table = {"kind": CUES, "audience": AUD, "impact": IMP}[field]
    return pick(table[e[field]], seed, i, "cue", field, j)


def date_str(seed, i, j):
    m = 1 + H(seed, i, "mo") % 12
    d = 1 + H(seed, i, j, "dy") % 28
    hh = H(seed, i, j, "hh") % 24
    mm = H(seed, i, j, "mm") % 60
    return "2024-%02d-%02d %02d:%02d" % (m, d, hh, mm)


def layout_table(seed, i, site, entries):
    fields = ["ticket", "system", "kind", "audience", "impact"]
    fields.sort(key=lambda f: H(seed, i, "fo", f))
    labels = {f: pick(LABELS[f], seed, i, "lab", f) for f in fields}
    cols = list(fields)
    extras = ["Owner", "Opened"]
    for x in extras:
        pos = H(seed, i, "ex", x) % (len(cols) + 1)
        cols.insert(pos, x)
    week = 1 + H(seed, i, "wk") % 52
    if H(seed, i, "hd") % 2 == 0:
        head = "%s web operations log for week %d, export from the ticket system" % (site, week)
        head = head.replace("%s web" % site, "%s web" % site)
    else:
        head = "Web operations log for site %s week %d export from the ticket system" % (site, week)
    lines = [head, ""]
    hdr = [labels.get(c, c) for c in cols]
    lines.append("| " + " | ".join(hdr) + " |")
    lines.append("|" + "---|" * len(cols))
    for j, e in enumerate(entries):
        cells = []
        for c in cols:
            if c == "ticket":
                cells.append(e["ticket"])
            elif c == "system":
                cells.append(e["system"])
            elif c in ("kind", "audience", "impact"):
                cells.append(cue_for(e, c, seed, i, j))
            elif c == "Owner":
                cells.append(pick(OWNERS, seed, i, j, "own"))
            else:
                cells.append(date_str(seed, i, j))
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    lines.append(pick(NOTES, seed, i, "tail"))
    return "\n".join(lines)


def layout_prose(seed, i, site, entries):
    week = 1 + H(seed, i, "wk") % 52
    if H(seed, i, "hd") % 2 == 0:
        intro = "%s web operations log for week %d follows. Each ticket is described in turn." % (site, week)
    else:
        intro = "This is the web operations log for %s covering week %d. Each ticket is described in turn." % (site, week)
    out = [intro]
    for j, e in enumerate(entries):
        k = cue_for(e, "kind", seed, i, j)
        a = cue_for(e, "audience", seed, i, j)
        im = cue_for(e, "impact", seed, i, j)
        note = pick(NOTES, seed, i, j, "note")
        v = H(seed, i, j, "tpl") % 3
        t, s = e["ticket"], e["system"]
        if v == 0:
            out.append("%s is on the %s. Status: %s. It is %s; impact: %s. %s" % (t, s, k, a, im, note))
        elif v == 1:
            out.append("For %s (%s) the log says %s; the system is %s and the log records %s. %s" % (s, t, k, a, im, note))
        else:
            out.append("%s Ticket %s, %s: %s. Audience: %s. Effect on users: %s." % (note, t, s, k, a, im))
    return " ".join(out[:1]) + "\n\n" + "\n".join(out[1:])


def layout_packet(seed, i, site, entries):
    week = 1 + H(seed, i, "wk") % 52
    if H(seed, i, "hd") % 2 == 0:
        head = "%s ops packet, week %d, %d short documents attached." % (site, week, len(entries))
        head = head.replace(site + " ops packet,", site + " ops packet")
    else:
        head = "Ops packet for the site %s week %d with %d short documents attached." % (site, week, len(entries))
    docs = [head]
    for j, e in enumerate(entries):
        k = cue_for(e, "kind", seed, i, j)
        a = cue_for(e, "audience", seed, i, j)
        im = cue_for(e, "impact", seed, i, j)
        owner = pick(OWNERS, seed, i, j, "own")
        note = pick(NOTES, seed, i, j, "note")
        when = date_str(seed, i, j)
        v = H(seed, i, j, "pk") % 2
        if v == 0:
            d = ("=== Document %d ===\nFrom: %s\nDate: %s\nSubject: %s %s\n"
                 "Body: Current state is %s. The system is %s and users see %s. %s" % (j + 1, owner, when, e["ticket"], e["system"], k, a, im, note))
        else:
            d = ("=== Document %d ===\nTicket note by %s on %s\n"
                 "Hello team, regarding %s on %s: %s. We list it as %s with %s. %s" % (j + 1, owner, when, e["ticket"], e["system"], k, a, im, note))
        docs.append(d)
    return "\n\n".join(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    seen = set()
    layouts = [layout_table, layout_prose, layout_packet]
    for i in range(args.per_task):
        salt = 0
        while True:
            site = make_site(seed, i, salt)
            entries = make_entries(seed, i, salt)
            lay = layouts[(i + seed) % 3]
            text = lay(seed, i, site, entries)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": "d-s%d-t297-%02d" % (seed, i), "sample_no": 297, "input": text,
               "facts": {"site_name": site, "entries": entries}}
        print(json.dumps(row))


main()
