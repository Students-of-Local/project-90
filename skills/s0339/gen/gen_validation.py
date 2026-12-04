import argparse
import hashlib
import json


NAMES = [
    "Front Office",
    "Warehouse Scanners",
    "Guest WiFi",
    "Harbor Dock",
    "Clinic Wing",
    "Cold Storage",
    "Badge Office",
    "Tool Crib",
    "Paint Booth",
    "Crew Lounge",
    "Parts Cage",
    "Ticket Window",
    "Server Closet",
    "Loading Dock",
    "Receiving Hall",
    "Training Room",
    "Records Room",
    "North Annex",
    "South Annex",
    "Mezzanine Desk",
    "Dispatch Bench",
    "Pharmacy Counter",
    "Imaging Suite",
    "Cafeteria Line",
    "Security Desk",
    "Badge Window",
]

SITES = [
    "Northgate Clinic",
    "Cedar Warehouse",
    "Ridge Plant",
    "Maple Court",
    "East Depot",
    "Summit Hall",
    "River Terminal",
    "Lake Offices",
    "Pine Shuttle",
    "Oak Foundry",
]

WINGS = ["NORTH", "SOUTH", "EAST", "WEST", "CORE", "DOCK", "YARD", "HALL", "LOFT", "PIER"]

BANNERS = [
    "FACILITIES CUTOVER PACKET",
    "NIGHT WINDOW RUNBOOK",
    "VENDOR TURN-UP SHEET",
    "CLOSET ACCEPTANCE CHECKLIST",
    "PLANT ENGINEERING SHEET",
    "CAGE ADDRESS WORKSHEET",
    "BILL OF MATERIALS PACKET",
    "COORDINATOR QUOTED SCHEDULE",
    "SHIFT HANDOVER PAGE",
    "PARAMETER WORKBOOK",
]

PURPOSES = [
    "This cutover packet is how the desk will define subnet parameters and configure networking equipment for installation or testing on the local area network and the wide area network.",
    "Night-window runbook for the crew that must define subnet parameters and configure networking equipment for installation or testing across the local area network and the wide area network.",
    "Vendor turn-up sheet used to define subnet parameters and to configure networking equipment for installation or testing of the local area network and the wide area network.",
    "Acceptance checklist for the closet crew who will define subnet parameters and configure networking equipment for installation or testing on the local area network and the wide area network.",
    "Plant engineering sheet used to define subnet parameters and configure networking equipment ahead of installation or testing on the local area network and the wide area network.",
    "Cage worksheet used to define subnet parameters and configure networking equipment for installation or testing of the local area network and the wide area network.",
    "Bill of materials with an addressing appendix so staff can define subnet parameters and configure networking equipment for installation or testing of the local area network and the wide area network.",
    "Coordinator packet whose schedules are what you use to define subnet parameters and configure networking equipment for installation or testing on the local area network and the wide area network.",
    "Shift handover for the tech who must define subnet parameters and configure networking equipment for installation or testing, covering the local area network and the wide area network.",
    "Parameter workbook used to define subnet parameters and configure networking equipment for installation or testing of the local area network and the wide area network before the window.",
]

FOOTERS = [
    "Send the finished parameter set back to the network desk.",
    "Leave the finished parameter set on the night board.",
    "The vendor waits on the finished parameter set.",
    "Sign the parameter set when the closet matches this checklist.",
    "File the parameter set with plant engineering.",
    "Pin the parameter set at the cage door.",
    "Attach the parameter set to the bill packet.",
    "Hand the parameter set to the coordinator before the window.",
    "The oncoming shift takes the parameter set from this page.",
    "Close the workbook once the parameter set is filled in.",
]

MESS = [
    "Cabling is dressed; ignore the hallway sketch.",
    "The night crew has badged in; use only this packet.",
    "Optics are staged on the cart; do not pull figures from the old survey.",
    "Power to the rack is already on; this page is the configuration source.",
    "The previous markup was voided; follow the lines on this page.",
    "Jack labels match this list and no other page.",
    "A separate floor drawing is not part of this configuration source.",
    "The paid vendor quote is not the configuration source.",
    "Spare optics in the cage bin are not part of this configuration source.",
    "Questions go to the network desk on the posted extension.",
]

SEG_HEADERS = [
    "Broadcast-domain segments",
    "Closet segments",
    "Surveyed segments for user communities",
    "Segment schedule for this closet",
    "Named segments to subnet",
    "Segments in the addressing groups",
    "Floor segments to define",
    "Surveyed segments",
    "Segment register",
    "Segments grouped for subnetting",
]

DEV_HEADERS = [
    "Equipment register",
    "Equipment to touch",
    "Equipment on the turn-up",
    "Equipment schedule",
    "Named equipment on the sheet",
    "Rack equipment",
    "Equipment lines",
    "Quoted equipment",
    "Handover equipment list",
    "Workbook equipment",
]

ORDERS = [
    ("purpose", "addr", "segs", "devs"),
    ("purpose", "devs", "addr", "segs"),
    ("segs", "purpose", "devs", "addr"),
    ("addr", "devs", "segs", "purpose"),
    ("devs", "segs", "addr", "purpose"),
    ("purpose", "segs", "addr", "devs"),
    ("devs", "addr", "segs", "purpose"),
    ("segs", "devs", "purpose", "addr"),
    ("addr", "segs", "purpose", "devs"),
    ("purpose", "devs", "segs", "addr"),
]

# Fixed per row so every seed still covers install and test, LAN and WAN, and every gear class.
PLANS = [
    (("hub", "lan", "test"), ("router", "wan", "install")),
    (("switch", "wan", "install"), ("controller", "lan", "test"), ("multiplexer", "wan", "install")),
    (("router", "lan", "install"), ("hub", "wan", "test"), ("switch", "lan", "test"), ("multiplexer", "wan", "install")),
    (("controller", "lan", "install"), ("router", "wan", "test"), ("hub", "lan", "install"), ("switch", "wan", "test"), ("multiplexer", "lan", "install")),
    (("multiplexer", "wan", "test"), ("switch", "lan", "install"), ("router", "lan", "test"), ("controller", "wan", "install"), ("hub", "lan", "test"), ("router", "wan", "install")),
    (("hub", "lan", "install"), ("switch", "wan", "test"), ("router", "lan", "test"), ("controller", "wan", "install"), ("multiplexer", "lan", "test"), ("router", "wan", "install"), ("hub", "lan", "test"), ("switch", "wan", "install")),
    (("controller", "wan", "test"), ("multiplexer", "lan", "install"), ("hub", "wan", "test")),
    (("switch", "lan", "test"), ("router", "wan", "install"), ("controller", "lan", "install"), ("hub", "wan", "test"), ("multiplexer", "lan", "install"), ("switch", "wan", "test"), ("router", "lan", "install")),
    (("multiplexer", "lan", "test"), ("hub", "wan", "install")),
    (("router", "wan", "test"), ("switch", "lan", "install"), ("controller", "wan", "test"), ("multiplexer", "lan", "install")),
]

SEG_N = [2, 4, 3, 6, 5, 2, 3, 6, 4, 5]

# First segment of each row. Chosen so subnet sizing crosses a real boundary.
FORCE = {
    0: (2, 0),
    1: (500, 100),
    2: (12, 10),
    3: (20, 12.5),
    4: (200, 0),
    5: (7, 0.5),
    6: (30, 100),
    7: (62, 0),
    8: (64, 25),
    9: (48, 50),
}

TOTALS = [4, 8, 12, 16, 24, 48]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0
        self.base = hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def u(self, m):
        digest = hashlib.sha256(self.base + f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(digest[:8], "big") % m


def phrase_in(text, phrase):
    if not phrase.strip():
        return False
    start = 0
    plen = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else " "
        after = text[found + plen] if found + plen < len(text) else " "
        if not before.isalnum() and not after.isalnum():
            return True
        start = found + 1


def pct(value, words):
    if isinstance(value, float) and value.is_integer():
        body = str(int(value))
    else:
        body = str(value)
    return body + (" percent" if words else "%")


def show_int(n):
    if n >= 1000:
        return f"{n:,}"
    return str(n)


def pick_names(r, k, blob):
    pool = [name for name in NAMES if not phrase_in(blob, name)]
    for i in range(len(pool) - 1, 0, -1):
        j = r.u(i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    if len(pool) < k:
        raise ValueError("names")
    return pool[:k]


def pool_for(r, row):
    if row == 0:
        return 1
    if row == 1:
        return 250
    hosts, growth = FORCE[row]
    avoid = {hosts}
    if type(growth) is int:
        avoid.add(growth)
    if row == 5:
        avoid.add(17)
    for _ in range(40):
        octet = 1 + r.u(250)
        if octet not in avoid:
            return octet
    octet = 33
    while octet in avoid or octet > 250:
        octet += 1
    return octet


def host_growth(r, row, j, banned):
    if j == 0:
        return FORCE[row]
    hosts = None
    for _ in range(80):
        candidate = 2 + r.u(180)
        if candidate not in banned:
            hosts = candidate
            break
    if hosts is None:
        hosts = 23
        while hosts in banned and hosts < 500:
            hosts += 1
    if r.u(4) == 0:
        options = [g for g in (0.5, 2.5, 7.5, 12.5) if int(g) != hosts]
        growth = options[r.u(len(options))]
    else:
        options = [g for g in (0, 5, 10, 15, 20, 25, 40, 50, 75) if g != hosts]
        growth = options[r.u(len(options))]
    return hosts, growth


def port_kind(row, j):
    if row == 5 and j == 0:
        return "big"
    if row == 0 and j == 0:
        return "full"
    if (row == 0 and j == 1) or (row == 8 and j == 1):
        return "empty"
    return "normal"


def pick_ports(r, avoid, kind):
    if kind == "big":
        return 1024, 17
    options = [n for n in TOTALS if n not in avoid]
    if not options:
        options = TOTALS[:]
    total = options[r.u(len(options))]
    if kind == "full":
        return total, total
    if kind == "empty":
        return total, 0
    choices = [u for u in range(total + 1) if u not in avoid]
    if not choices:
        choices = list(range(total + 1))
    return total, choices[r.u(len(choices))]


def make_hostname(r, used, avoid):
    for _ in range(2000):
        wing = WINGS[r.u(len(WINGS))]
        left = 10 + r.u(90)
        right = 10 + r.u(90)
        if left in avoid or right in avoid:
            continue
        hostname = f"IDF-{wing}-{left:02d}-{right:02d}"
        if hostname not in used:
            used.add(hostname)
            return hostname
    hostname = "IDF-PIER-98-97"
    while hostname in used:
        hostname += "X"
    used.add(hostname)
    return hostname


def pick_vlans(r, k, banned):
    out = []
    tries = 0
    while len(out) < k and tries < 500:
        tries += 1
        vlan = 100 + r.u(800)
        if vlan in out or vlan in banned:
            continue
        out.append(vlan)
    vlan = 2100
    while len(out) < k:
        if vlan not in out and vlan not in banned:
            out.append(vlan)
        vlan += 1
        if vlan > 4000:
            raise ValueError("vlan")
    return out


def make_segments(r, row, k, pool, blob):
    names = pick_names(r, k, blob)
    banned = {pool, 16}
    if row == 5:
        banned.add(17)
        banned.add(1024)
    segs = []
    for j in range(k):
        hosts, growth = host_growth(r, row, j, banned)
        segs.append({"name": names[j], "vlan_id": 0, "hosts": hosts, "growth_percent": growth})
        banned.add(hosts)
        if type(growth) is int:
            banned.add(growth)
    return segs, banned


def make_devices(r, row, banned):
    avoid = set(banned)
    used_names = set()
    devs = []
    for j, (typ, scope, mode) in enumerate(PLANS[row]):
        total, used_ports = pick_ports(r, avoid, port_kind(row, j))
        avoid.add(total)
        avoid.add(used_ports)
        hostname = make_hostname(r, used_names, avoid)
        devs.append({
            "hostname": hostname,
            "device_type": typ,
            "scope": scope,
            "mode": mode,
            "ports_total": total,
            "ports_used": used_ports,
        })
    return devs


def seg_line(style, seg, words):
    name = seg["name"]
    tag = f"VLAN tag {seg['vlan_id']}"
    hosts = f"{seg['hosts']} current hosts"
    allow = f"allowance {pct(seg['growth_percent'], words)}"
    if style == 0:
        return f"{name}    {tag}    {hosts}    {allow}"
    if style == 1:
        return f"{name}\n  {hosts}\n  {allow}\n  {tag}"
    if style == 2:
        return f"{name}; {tag}; {hosts}; {allow}"
    if style == 3:
        return f"{name} / {hosts} / {tag} / {allow}"
    if style == 4:
        return f"Broadcast domain {name} is filed with {tag}, {hosts}, {allow}."
    if style == 5:
        return f"{allow} / {hosts} / {tag} / {name}"
    if style == 6:
        return f"[ ] {name} :: {hosts} :: {tag} :: {allow}"
    if style == 7:
        return f"entry {name} -> {hosts} -> {allow} -> {tag}"
    if style == 8:
        return f"{hosts} :: {name} :: {allow} :: {tag}"
    return f"{name}\n    {allow}\n    {tag}\n    {hosts}"


def dev_line(style, dev):
    node = dev["hostname"]
    kind = f"class {dev['device_type']}"
    fabric = "LAN" if dev["scope"] == "lan" else "WAN"
    cloth = f"fabric {fabric}"
    job = f"job {dev['mode']}"
    fitted = f"{show_int(dev['ports_total'])} ports fitted"
    patched = f"{show_int(dev['ports_used'])} ports patched"
    if style == 0:
        return f"node {node}    {kind}    {cloth}    {job}    {fitted}    {patched}"
    if style == 1:
        return f"node {node}\n  {job}\n  {cloth}\n  {kind}\n  {patched}\n  {fitted}"
    if style == 2:
        return f"{kind}; node {node}; {cloth}; {fitted}; {patched}; {job}"
    if style == 3:
        return f"{job} / {kind} / {cloth} / node {node} / {patched} / {fitted}"
    if style == 4:
        return f"Gear line for node {node}: {kind}, {cloth}, {job}, {fitted}, {patched}."
    if style == 5:
        return f"{patched} / {fitted} / {job} / {cloth} / {kind} / node {node}"
    if style == 6:
        return f"[ ] node {node} :: {kind} :: {cloth} :: {job} :: {fitted} :: {patched}"
    if style == 7:
        return f"{cloth} -> {job} -> node {node} -> {kind} -> {fitted} -> {patched}"
    if style == 8:
        return f"chassis {node} :: {job} :: {kind} :: {cloth} :: {patched} :: {fitted}"
    return f"node {node}\n    {patched}\n    {fitted}\n    {job}\n    {cloth}\n    {kind}"


def addr_line(style, octet):
    block = f"10.{octet}.0.0/16"
    n = str(octet)
    lines = [
        f"Reserved block {block}. Middle octet on that block: {n}.",
        f"Closet prefix {block} carries middle octet {n}.",
        f"IP plan shows {block}; worksheet middle octet {n}.",
        f"Allocated prefix {block} (middle octet {n}).",
        f"Addressing anchor {block}; the middle octet equals {n}.",
        f"Use {block} for this site, middle octet {n}.",
        f"Block assigned {block} with the middle octet shown as {n}.",
        f"Site prefix {block}. Recorded middle octet {n}.",
        f"From the IP worksheet: {block}, middle octet {n}.",
        f"Anchor prefix {block}. Its middle octet is {n}.",
    ]
    return lines[style]


def section(header, lines, style):
    sep = "\n\n" if style in (1, 9) else "\n"
    return header + " -- keep this sequence\n" + sep.join(lines)


def glue(parts):
    text = "\n\n".join(parts)
    return "\n".join(line.rstrip() for line in text.split("\n"))


def render(style, facts, site, ticket, mess):
    words = style % 2 == 1
    parts = {
        "purpose": PURPOSES[style],
        "addr": addr_line(style, facts["pool_octet2"]),
        "segs": section(SEG_HEADERS[style], [seg_line(style, seg, words) for seg in facts["segments"]], style),
        "devs": section(DEV_HEADERS[style], [dev_line(style, dev) for dev in facts["devices"]], style),
    }
    body = [parts[key] for key in ORDERS[style]]
    head = f"{BANNERS[style]}\nSite {site}. Ticket {ticket}.\n{mess}"
    return glue([head, *body, FOOTERS[style]])


def validate(facts):
    pool = facts["pool_octet2"]
    if type(pool) is not int or not 1 <= pool <= 250:
        raise ValueError("pool")
    segs = facts["segments"]
    devs = facts["devices"]
    if type(segs) is not list or not 2 <= len(segs) <= 6:
        raise ValueError("segments")
    if type(devs) is not list or not 2 <= len(devs) <= 8:
        raise ValueError("devices")
    seen_vlan = set()
    for seg in segs:
        if type(seg["vlan_id"]) is not int or seg["vlan_id"] in seen_vlan:
            raise ValueError("vlan")
        seen_vlan.add(seg["vlan_id"])
        if type(seg["hosts"]) is not int or not 2 <= seg["hosts"] <= 500:
            raise ValueError("hosts")
        growth = seg["growth_percent"]
        if type(growth) not in (int, float) or not 0 <= growth <= 100:
            raise ValueError("growth")
        if not seg["name"].strip():
            raise ValueError("name")
    seen_host = set()
    for dev in devs:
        if dev["hostname"] in seen_host or not dev["hostname"].strip():
            raise ValueError("hostname")
        seen_host.add(dev["hostname"])
        if type(dev["ports_total"]) is not int or type(dev["ports_used"]) is not int:
            raise ValueError("ports")
        if dev["ports_used"] > dev["ports_total"] or dev["ports_total"] < 1:
            raise ValueError("ports")
        if dev["device_type"] not in ("hub", "switch", "router", "controller", "multiplexer"):
            raise ValueError("type")
        if dev["scope"] not in ("lan", "wan") or dev["mode"] not in ("install", "test"):
            raise ValueError("mode")


def assert_stated(facts, text):
    if not phrase_in(text, str(facts["pool_octet2"])):
        raise ValueError("pool text")
    for seg in facts["segments"]:
        if not phrase_in(text, seg["name"]):
            raise ValueError("name text")
        if not phrase_in(text, str(seg["vlan_id"])):
            raise ValueError("vlan text")
        if not phrase_in(text, str(seg["hosts"])):
            raise ValueError("hosts text")
        body = str(seg["growth_percent"])
        if isinstance(seg["growth_percent"], float) and seg["growth_percent"].is_integer():
            body = str(int(seg["growth_percent"]))
        if (body + "%") not in text and (body + " percent") not in text:
            raise ValueError("growth text")
    for dev in facts["devices"]:
        if not phrase_in(text, dev["hostname"]):
            raise ValueError("hostname text")
        if not phrase_in(text, dev["device_type"]):
            raise ValueError("type text")
        if not phrase_in(text, dev["mode"]):
            raise ValueError("mode text")
        fabric = "LAN" if dev["scope"] == "lan" else "WAN"
        if not phrase_in(text, fabric):
            raise ValueError("fabric text")
        if not phrase_in(text, show_int(dev["ports_total"])):
            raise ValueError("total text")
        if not phrase_in(text, show_int(dev["ports_used"])):
            raise ValueError("used text")


def case(seed, n):
    row = n % 10
    r = R(seed, n)
    pool = pool_for(r, row)
    blob = " ".join((
        BANNERS[row], PURPOSES[row], FOOTERS[row], MESS[row], SITES[row],
        SEG_HEADERS[row], DEV_HEADERS[row],
    ))
    segs, banned = make_segments(r, row, SEG_N[row], pool, blob)
    devs = make_devices(r, row, banned)
    for dev in devs:
        banned.add(dev["ports_total"])
        banned.add(dev["ports_used"])
    for seg, vlan in zip(segs, pick_vlans(r, len(segs), banned)):
        seg["vlan_id"] = vlan
    facts = {"pool_octet2": pool, "segments": segs, "devices": devs}
    validate(facts)
    ticket = f"WO-{4100 + r.u(5000)}"
    text = render(row, facts, SITES[row], ticket, MESS[row])
    assert_stated(facts, text)
    return facts, text


def build(seed, per_task):
    rows = []
    for i in range(per_task):
        facts, text = case(seed, i)
        rows.append({"id": f"v-t339-{i:02d}", "sample_no": 339, "input": text, "facts": facts})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
