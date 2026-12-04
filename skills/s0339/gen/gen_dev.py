import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], 'big') % m

    def pick(self, L):
        return L[self.u(len(L))]

    def shuffle(self, L):
        L = list(L)
        for i in range(len(L) - 1, 0, -1):
            j = self.u(i + 1)
            L[i], L[j] = L[j], L[i]
        return L


NAMES = ["Front Office", "Warehouse Scanners", "Guest WiFi", "Printers", "Lab", "Finance",
         "Voice", "Security Cameras", "Server Room", "HR", "Conference Rooms",
         "Production Floor", "Reception", "Building Automation", "IoT Sensors",
         "Dock Scanners", "Student Lab", "Library", "Management", "Harbor Supply Co Dock",
         "guest wifi", "Back Office", "Clinic Wing", "Kitchen Tablets", "Loading Bay"]
SITES = ["Northgate Clinic", "Harbor Annex", "Ridge Campus", "Eastside Depot", "Maple Court Offices",
         "Riverbend Plant", "Cedar Park School", "Lakeview Warehouse", "Summit Dental Group"]
LOCS = ["2F", "EDGE", "CORE", "DC", "B1", "WH", "IDF3", "MDF", "3F", "ANNEX"]
TYPES = ["hub", "switch", "router", "controller", "multiplexer"]
PREFIX = {"hub": ["HUB"], "switch": ["SW", "SW", "ASW", "DSW"], "router": ["RTR", "RTR", "GW"],
          "controller": ["WLC", "CTL", "WC"], "multiplexer": ["MUX", "MX"]}
GROW = [0, 0, 5, 10, 10, 15, 20, 25, 30, 40, 50, 75, 100, 12.5, 7.5, 2.5]
TOTALS = [4, 8, 12, 16, 24, 24, 48, 5, 10, 26, 52]


def req(h, g):
    g10 = int(round(g * 10))
    return -(-h * (1000 + g10) // 1000)


def gen_segments(r):
    k = 2 + r.u(5)
    names = r.shuffle(NAMES)[:k]
    m = r.u(3)
    if m == 0:
        start = r.pick([10, 100, 200])
        step = r.pick([10, 20, 5])
        vl = [start + step * j for j in range(k)]
    else:
        s = []
        while len(s) < k:
            v = 2 + r.u(998)
            if v not in s:
                s.append(v)
        vl = sorted(s) if m == 1 else s
    segs = []
    for j in range(k):
        kind = r.pick([0, 1, 2, 3, 0, 1])
        if kind == 0:
            h = 2 + r.u(499)
            g = r.pick(GROW)
        elif kind == 3:
            h = 2 + r.u(4)
            g = r.pick(GROW)
        else:
            u = r.pick([6, 14, 30, 62, 126, 254])
            g = r.pick([0, 10, 20, 25, 50])
            h = min(u, 500)
            while h > 2 and req(h, g) > u:
                h -= 1
            if kind == 2 and h + 1 <= 500:
                h += 1
        h = max(2, min(500, h))
        segs.append({"name": names[j], "vlan_id": vl[j], "hosts": h, "growth_percent": g})
    return segs


def gen_devices(r, i):
    k = 2 + r.u(7)
    devs = []
    used_names = set()
    for j in range(k):
        ty = TYPES[(r.u(5) + (j if r.u(2) else 0)) % 5]
        if ty in ("hub", "controller"):
            sc = "lan"
        elif ty == "multiplexer":
            sc = "wan" if r.u(5) else "lan"
        else:
            sc = r.pick(["lan", "wan"])
        mode = r.pick(["install", "test"])
        tot = r.pick(TOTALS)
        kind = r.u(5)
        if kind == 0:
            used = tot
        elif kind == 1:
            used = 0
        else:
            used = r.u(tot + 1)
        while True:
            pre = r.pick(PREFIX[ty])
            nn = 1 + r.u(12)
            loc = r.pick(LOCS)
            f = r.u(3)
            if f == 0:
                hn = f"{pre}-{loc}-{nn:02d}"
            elif f == 1:
                hn = f"{pre}-{nn:02d}"
            else:
                hn = f"{pre}-{loc}-{nn}"
            if r.u(6) == 0:
                hn = hn.lower()
            if hn.lower() not in used_names:
                used_names.add(hn.lower())
                break
        devs.append({"hostname": hn, "device_type": ty, "scope": sc, "mode": mode,
                     "ports_total": tot, "ports_used": used})
    return devs


def pct(r, g):
    s = str(g)
    return f"{s}%" if r.u(2) else f"{s} percent"


def noise(r):
    amt = 4000 + r.u(90000)
    amt_s = f"{amt:,}" if r.u(2) else str(amt)
    opts = [
        f"Cabling budget approved: ${amt_s}.",
        f"PO {20000 + r.u(70000)} covers patch cables and optics, total {amt_s} USD.",
        f"Maintenance window: 2024-0{1 + r.u(9)}-1{r.u(9)} 22:00 to 02:00.",
        f"Contact the NOC desk, ext {1000 + r.u(8999)}.",
        "Cabling is already pulled and labeled.",
    ]
    return r.pick(opts)


def render_table(r, cols):
    cols = r.shuffle(cols)
    n = len(cols[0][1])
    style = r.u(3)
    labels = [c[0] for c in cols]
    lines = []
    if style == 2:
        widths = [max([len(l)] + [len(x) for x in cells]) for l, cells in cols]
        def line(vals):
            return " | ".join(v.ljust(w) for v, w in zip(vals, widths)).rstrip()
        lines.append(line(labels))
        lines.append("-+-".join("-" * w for w in widths))
        for a in range(n):
            lines.append(line([c[1][a] for c in cols]))
    elif style == 0:
        lines.append("| " + " | ".join(labels) + " |")
        lines.append("|" + "|".join("---" for _ in labels) + "|")
        for a in range(n):
            lines.append("| " + " | ".join(c[1][a] for c in cols) + " |")
    else:
        lines.append(" | ".join(labels))
        for a in range(n):
            lines.append(" | ".join(c[1][a] for c in cols))
    return "\n".join(lines)


def pool_sentence(r, o):
    t = r.u(3)
    if t == 0:
        return f"The site address pool is 10.{o}.0.0/16, so the second octet is {o}."
    if t == 1:
        return f"Addressing comes out of 10.{o}.0.0/16 (octet 2 = {o})."
    return f"Use pool 10.{o}.0.0/16; the pool octet is {o}."


def layout_table(r, facts, ref, site):
    o = facts["pool_octet2"]
    segs, devs = facts["segments"], facts["devices"]
    title = r.pick(["NETWORK WORK ORDER", "Site Network Work Order", "WORK ORDER"])
    head = f"{title} {ref} - {site}"
    pool = r.pick([f"Address pool: 10.{o}.0.0/16 (second octet {o})",
                   f"Pool 10.{o}.0.0/16, i.e. octet 2 = {o}",
                   f"Site pool: 10.{o}.0.0/16 - second octet is {o}"])
    scols = [
        (r.pick(["VLAN", "VLAN ID", "VID"]), [str(s["vlan_id"]) for s in segs]),
        (r.pick(["Segment", "Network name", "Name"]), [s["name"] for s in segs]),
        (r.pick(["Hosts", "Endpoints", "Qty", "Active hosts"]), [str(s["hosts"]) for s in segs]),
        (r.pick(["Growth", "Headroom", "Growth allowance", "Exp. growth"]), [pct(r, s["growth_percent"]) for s in segs]),
    ]
    dcols = [
        (r.pick(["Hostname", "Device", "Host"]), [d["hostname"] for d in devs]),
        (r.pick(["Type", "Device type", "Role"]), [d["device_type"] for d in devs]),
        (r.pick(["Network", "Scope", "Side"]), [d["scope"].upper() for d in devs]),
        (r.pick(["Ports", "Port count", "Total ports"]), [str(d["ports_total"]) for d in devs]),
        (r.pick(["In use", "Used", "Ports used", "Occupied"]), [str(d["ports_used"]) for d in devs]),
        (r.pick(["Work", "Task", "Action"]), [d["mode"] for d in devs]),
    ]
    st = "Segments:\n" + render_table(r, scols)
    et = "Equipment:\n" + render_table(r, dcols)
    secs = [st, et] if r.u(2) else [et, st]
    return "\n".join([head, pool, "", secs[0], "", secs[1], "", noise(r)])


def seg_sentence(r, s, hl, force=None):
    p = pct(r, s["growth_percent"])
    t = r.u(4) if force is None else force
    n, v, h = s["name"], s["vlan_id"], s["hosts"]
    if t == 0:
        return f"{n} is VLAN {v} with {h} {hl} and a {p} growth allowance."
    if t == 1:
        return f"VLAN {v} ({n}) carries {h} {hl} today; plan for {p} growth."
    if t == 2:
        return f"For {n} (VLAN {v}) we count {h} {hl}, with growth expected at {p}."
    return f"The {n} segment, VLAN {v}, has {h} {hl} now and room to grow by {p}."


def dev_sentence(r, d, force=None):
    t = r.u(3) if force is None else force
    h, ty, sc = d["hostname"], d["device_type"], d["scope"].upper()
    tot, used, mode = d["ports_total"], d["ports_used"], d["mode"]
    if t == 0:
        return f"{h} is a {ty} on the {sc}; {tot} ports in total, {used} already in use. Work requested: {mode}."
    if t == 1:
        return f"On the {sc}, {h} ({ty}) shows {used} of {tot} ports used and is scheduled to {mode}."
    return f"Please {mode} the {ty} {h} ({sc}); it has {tot} ports in all and {used} are occupied."


def layout_prose(r, facts, ref, site):
    o = facts["pool_octet2"]
    segs, devs = facts["segments"], facts["devices"]
    hl = r.pick(["hosts", "endpoints", "active hosts"])
    start = r.u(3)
    pool_s = pool_sentence(r, o)
    ss = [seg_sentence(r, s, hl, 0 if (start == 1 and j == 0) else None) for j, s in enumerate(segs)]
    ds = [dev_sentence(r, d, 0 if (start == 2 and j == 0) else None) for j, d in enumerate(devs)]
    sep = r.pick([" ", "\n"])
    if start == 0:
        parts = [f"Work order {ref} for {site}. " + pool_s, sep.join(ss), sep.join(ds), noise(r)]
    elif start == 1:
        parts = [sep.join(ss), pool_s, sep.join(ds), noise(r)]
    else:
        parts = [sep.join(ds), pool_s, sep.join(ss), noise(r)]
    return "\n\n".join(parts)


def layout_packet(r, facts, ref, site):
    o = facts["pool_octet2"]
    segs, devs = facts["segments"], facts["devices"]
    hl = r.pick(["hosts", "endpoints", "qty"])
    memo = (f"=== Memo {ref} ===\nSubject: {site} network work\n"
            + pool_sentence(r, o) + "\n" + noise(r))
    lines = []
    for s in segs:
        p = pct(r, s["growth_percent"])
        if r.u(2):
            lines.append(f"- {s['name']}: VLAN {s['vlan_id']}, {s['hosts']} {hl}, growth {p}")
        else:
            lines.append(f"- VLAN {s['vlan_id']} / {s['name']} / {s['hosts']} {hl} / {p} growth")
    cr = f"=== Change request CR-{r.u(9000) + 1000} ===\nVLANs to define:\n" + "\n".join(lines)
    dl = []
    for d in devs:
        h, ty, sc = d["hostname"], d["device_type"], d["scope"].upper()
        if r.u(2):
            dl.append(f"- {h} | {ty} | {sc} | {d['ports_total']} ports, {d['ports_used']} used | {d['mode']}")
        else:
            dl.append(f"- {d['mode']} {ty} {h} on the {sc}: {d['ports_used']} of {d['ports_total']} ports in use")
    rack = f"=== Rack sheet {r.pick(['RS', 'RK'])}-{r.u(900) + 100} ===\n" + "\n".join(dl)
    docs = [cr, rack]
    if r.u(2):
        docs = [rack, cr]
    return "\n\n".join([memo] + docs)


def find_word(text, w):
    idx = 0
    while True:
        j = text.find(w, idx)
        if j < 0:
            return False
        b = text[j - 1] if j > 0 else " "
        a = text[j + len(w)] if j + len(w) < len(text) else " "
        if not (b.isalnum() or b == "-") and not (a.isalnum() or a == "-"):
            return True
        idx = j + 1


def check(facts, text):
    toks = set()
    cleaned = "".join(c if (c.isdigit() or c == ".") else " " for c in text)
    for t in cleaned.split():
        toks.add(t.strip("."))
    def hasnum(n):
        return str(n) in toks
    if not hasnum(facts["pool_octet2"]):
        return False
    for s in facts["segments"]:
        if not find_word(text, s["name"]):
            return False
        if not (hasnum(s["vlan_id"]) and hasnum(s["hosts"])):
            return False
        g = str(s["growth_percent"])
        if (g + "%") not in text and (g + " percent") not in text:
            return False
    for d in facts["devices"]:
        if not find_word(text, d["hostname"]):
            return False
        for key in ("device_type", "mode"):
            if not find_word(text, d[key]):
                return False
        if not find_word(text, d["scope"].upper()):
            return False
        if not (hasnum(d["ports_total"]) and hasnum(d["ports_used"])):
            return False
        if d["ports_used"] > d["ports_total"]:
            return False
    return True


def build(seed, i, attempt):
    r = R(seed, i * 100 + attempt)
    facts = {"pool_octet2": 1 + r.u(250), "segments": gen_segments(r), "devices": gen_devices(r, i)}
    ref = f"WO-{seed}{3000 + r.u(6000)}"
    site = r.pick(SITES)
    lay = (i + seed) % 3
    if lay == 0:
        text = layout_table(r, facts, ref, site)
    elif lay == 1:
        text = layout_prose(r, facts, ref, site)
    else:
        text = layout_packet(r, facts, ref, site)
    return facts, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        chosen = None
        for attempt in range(40):
            facts, text = build(a.seed, i, attempt)
            norm = " ".join(text.lower().split())
            if check(facts, text) and norm not in seen:
                chosen = (facts, text)
                seen.add(norm)
                break
        if chosen is None:
            continue
        facts, text = chosen
        row = {"id": f"d-s{a.seed}-t339-{i:02d}", "sample_no": 339, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
