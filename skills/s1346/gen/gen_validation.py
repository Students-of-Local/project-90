import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1346

TOWER_ROOTS = [
    "Harbor Ridge", "Pine Gap", "Mill Creek", "Red Mesa", "Lone Oak",
    "Ash Hollow", "Cedar Bluff", "Granite Spur", "Willow Bend", "Copper Flats",
    "Birch Knob", "Stone Ford", "Maple Glen", "Iron Bluff", "Sandy Hook",
    "Blue Knob", "Dry Creek", "Elk Ridge", "Cold Spring", "Round Barn",
    "Twin Butte", "Sage Flat", "Little River", "Black Mesa", "White Oak",
    "Fern Hollow", "Pilot Knob", "Canyon Rim", "Otter Slide", "Quarry Hill",
]

COUNTY_ROOTS = [
    "Adler", "Baines", "Crowe", "Dalton", "Ellison", "Fremont", "Gable",
    "Harlan", "Ives", "Jasper", "Keene", "Larkin", "Mercer", "Nolan",
    "Orchard", "Porter", "Quincy", "Rowan", "Shelby", "Tate", "Ulster",
    "Vance", "Webb", "Yates", "Holton", "Irwin",
]

JOBS = [
    "sector antenna swap",
    "lighting inspection",
    "guy-wire tension check",
    "shelter filter change",
    "line sweep",
    "ground kit install",
    "beacon relay",
    "ice-bridge repair",
    "feedline inspection",
    "waveguide dry-out",
]

CUES = {
    "active": ["Active", "In service"],
    "decommissioned": ["Decommissioned", "Dismantled"],
    "planned": ["Planned", "Not yet built"],
}

PATTERNS = [
    ["cross"],
    ["lat0_west"],
    ["lon0_south"],
    ["ne", "nw", "se", "sw"],
    ["ne"],
    ["sw", "cross"],
    ["nw", "se", "lat0_west"],
    ["ne", "sw"],
    ["lon0_south"],
    ["lat0_east", "nw", "se"],
]

INTROS = [
    "TOWER CREW DISPATCH PACKET\nRegional install desk. Climb list and mapping software site export for today's tower work.",
    "NIGHT HANDOFF, STRUCTURE RUN SHEET\nDawn crew packet. Ticketed towers and the mapping software export from the overnight console.",
    "FIELD COPY, MAP CONSOLE PULL\nWork to be performed is on the tickets. The mapping software export is the position record.",
    "WEEKLY CLIMB LIST\nTower install and repair. Mapping software supplied the site rows and the header dividing lines.",
    "INSTALL AND REPAIR JACKET\nTickets name the tower sites where work is to be performed. The mapping software pull carries the positions.",
    "COUNTY CREW PACKET\nMapping software export transcribed from the console, with the work tickets for this run.",
    "COVER SHEET AND TICKETS\nThe cover grid is the mapping software header. The body lists tower sites and the work tickets.",
    "STRUCTURE REGISTER\nMapping software export for the district, plus the tickets that say where work is to be performed.",
    "YARD RELEASE PACKET\nTake-down and build work share this mapping software export. Tickets are the work list.",
    "DAWN BRIEFING SHEET\nTower sites for today's work are the tickets. Coordinates are the mapping software export rows.",
]

SECTION_ORDER = [
    ("sites", "tickets", "zone", "intro"),
    ("intro", "zone", "sites", "tickets"),
    ("intro", "sites", "zone", "tickets"),
    ("zone", "intro", "tickets", "sites"),
    ("tickets", "sites", "zone", "intro"),
    ("sites", "intro", "tickets", "zone"),
    ("zone", "tickets", "intro", "sites"),
    ("tickets", "zone", "sites", "intro"),
    ("sites", "zone", "tickets", "intro"),
    ("intro", "tickets", "sites", "zone"),
]

PERMS = [
    ["longitude", "site_id", "latitude", "cue", "site_name", "county"],
    ["site_name", "longitude", "county", "site_id", "latitude", "cue"],
    None,
    ["cue", "latitude", "county", "longitude", "site_name", "site_id"],
    ["site_id", "site_name", "cue", "latitude", "county", "longitude"],
    ["county", "site_id", "longitude", "cue", "latitude", "site_name"],
    None,
    ["latitude", "cue", "site_name", "site_id", "county", "longitude"],
    ["site_name", "county", "latitude", "site_id", "cue", "longitude"],
    ["cue", "longitude", "site_id", "site_name", "latitude", "county"],
]

SEPS = [" | ", " ~ ", "\t", " // ", "; ", " * ", " :: ", " <> ", " / ", " >> "]

HEAD = {
    "site_id": "Site",
    "site_name": "Structure",
    "county": "County",
    "latitude": "Lat",
    "longitude": "Lon",
    "cue": "Lifecycle",
}

SITE_TITLES = [
    "Mapping software site export, file order",
    "Map console rows",
    "GIS pull, one tower site per block",
    "Exported tower sites",
    "Site register from mapping software",
    "Console transcription",
    "Mapping software body, card per site",
    "Structures on the map pull",
    "site_export",
    "Coordinate rows from mapping software",
]


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")

    def randint(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)


def shuffled(draw, items):
    arr = list(items)
    for i in range(len(arr) - 1, 0, -1):
        j = draw.randint(0, i)
        arr[i], arr[j] = arr[j], arr[i]
    return arr


def from_tenths(tenth):
    sign = "-" if tenth < 0 else ""
    magnitude = abs(tenth)
    token = f"{sign}{magnitude // 10}.{magnitude % 10}"
    value = json.loads(token)
    if json.dumps(value) != token:
        raise RuntimeError("number token drifted")
    return value


def deltas(kind, draw):
    if kind == "cross":
        return 0, 0
    if kind == "lat0_west":
        return 0, -draw.randint(1, 15)
    if kind == "lon0_south":
        return -draw.randint(1, 15), 0
    if kind == "lat0_east":
        return 0, draw.randint(1, 15)
    mag_lat = draw.randint(1, 15)
    mag_lon = draw.randint(1, 15)
    if kind == "ne":
        return mag_lat, mag_lon
    if kind == "nw":
        return mag_lat, -mag_lon
    if kind == "se":
        return -mag_lat, mag_lon
    if kind == "sw":
        return -mag_lat, -mag_lon
    raise RuntimeError("unknown offset")


def take_code(draw, prefix, used):
    for _ in range(10000):
        code = f"{prefix}-{draw.randint(1000, 9999)}"
        if code not in used:
            used.add(code)
            return code
    raise RuntimeError("codes exhausted")


def spare_xy(draw, split_lat_t, split_lon_t, used):
    for _ in range(300):
        xy = (split_lat_t + draw.randint(-15, 15), split_lon_t + draw.randint(-15, 15))
        if xy not in used:
            used.add(xy)
            return xy
    raise RuntimeError("coordinates exhausted")


def mirror_xy(xy, split_lat_t, split_lon_t, used):
    cand = (2 * split_lat_t - xy[0], 2 * split_lon_t - xy[1])
    if cand not in used:
        used.add(cand)
        return cand
    cand = (split_lat_t - 15, split_lon_t - 15)
    while cand in used:
        cand = (cand[0], cand[1] + 1)
        if cand[1] > split_lon_t + 20:
            raise RuntimeError("mirror exhausted")
    used.add(cand)
    return cand


def build_packet(draw, index):
    variant = index % 10
    kinds = PATTERNS[variant]
    tower_roots = shuffled(draw, TOWER_ROOTS)
    county_roots = shuffled(draw, COUNTY_ROOTS)
    job_words = shuffled(draw, JOBS)
    split_lat_t = draw.randint(330, 440)
    split_lon_t = -draw.randint(930, 1080)
    used_xy = set()
    used_codes = set()
    cursor = {"tower": 0, "county": 0}

    def next_tower():
        name = tower_roots[cursor["tower"]] + " Tower"
        cursor["tower"] += 1
        return name

    def next_county():
        name = county_roots[cursor["county"]] + " County"
        cursor["county"] += 1
        return name

    shared_tower = next_tower() if variant == 7 else None
    orders = []
    sites = []
    cues = []
    matched_xy = []
    for j, kind in enumerate(kinds):
        dlat, dlon = deltas(kind, draw)
        xy = (split_lat_t + dlat, split_lon_t + dlon)
        if xy in used_xy:
            raise RuntimeError("matched coordinates collided")
        used_xy.add(xy)
        matched_xy.append(xy)
        this_tower = shared_tower if shared_tower else next_tower()
        this_county = next_county()
        status = ("active", "decommissioned", "planned")[(index + j) % 3]
        orders.append({
            "order_no": take_code(draw, "WO", used_codes),
            "tower_name": this_tower,
            "county": this_county,
        })
        sites.append({
            "site_id": take_code(draw, "TWR", used_codes),
            "site_name": this_tower,
            "county": this_county,
            "latitude": from_tenths(xy[0]),
            "longitude": from_tenths(xy[1]),
            "status": status,
        })
        cues.append(CUES[status][(index + j) % 2])

    def add_site(name, county_name, xy, status, slot):
        sites.append({
            "site_id": take_code(draw, "TWR", used_codes),
            "site_name": name,
            "county": county_name,
            "latitude": from_tenths(xy[0]),
            "longitude": from_tenths(xy[1]),
            "status": status,
        })
        cues.append(CUES[status][slot % 2])

    decoy_status = "decommissioned" if sites[0]["status"] == "active" else "active"
    add_site(
        orders[0]["tower_name"],
        next_county(),
        mirror_xy(matched_xy[0], split_lat_t, split_lon_t, used_xy),
        decoy_status,
        index + 1,
    )
    add_site(
        next_tower(),
        orders[0]["county"],
        spare_xy(draw, split_lat_t, split_lon_t, used_xy),
        "planned",
        index + 2,
    )
    present = {site["status"] for site in sites}
    filler = "decommissioned"
    for needed in ("active", "decommissioned", "planned"):
        if needed not in present:
            filler = needed
            break
    add_site(
        next_tower(),
        next_county(),
        spare_xy(draw, split_lat_t, split_lon_t, used_xy),
        filler,
        index + 3,
    )
    extra_count = (1, 2, 1, 2, 3, 1, 2, 2, 3, 1)[variant]
    for extra in range(extra_count):
        add_site(
            next_tower(),
            next_county(),
            spare_xy(draw, split_lat_t, split_lon_t, used_xy),
            ("planned", "decommissioned", "active")[extra % 3],
            index + 4 + extra,
        )

    paired = shuffled(draw, list(zip(sites, cues)))
    sites = [item[0] for item in paired]
    cues = [item[1] for item in paired]
    facts = {
        "zone_split_lat": from_tenths(split_lat_t),
        "zone_split_lon": from_tenths(split_lon_t),
        "work_orders": orders,
        "sites": sites,
    }
    jobs = [job_words[j] for j in range(len(orders))]
    return facts, cues, jobs


def order_block(style, orders, jobs):
    lines = []
    if style == 0:
        lines.append("Open tickets (packet order, top of the stack first)")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['order_no']} | {wo['tower_name']} | {wo['county']} | {job}")
    elif style == 1:
        lines.append("Tickets to locate, jacket order")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['county']} / {wo['order_no']} / {job} / {wo['tower_name']}")
    elif style == 2:
        lines.append("Work to be performed, from the top of the stack")
        for wo, job in zip(orders, jobs):
            lines.append(f"Ticket {wo['order_no']}")
            lines.append(f"Job {job}")
            lines.append(f"Structure {wo['tower_name']}")
            lines.append(f"County {wo['county']}")
            lines.append("---")
    elif style == 3:
        lines.append("Climb list")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['tower_name']} <- {wo['order_no']} <- {wo['county']} <- {job}")
    elif style == 4:
        lines.append("Dispatch tickets")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['order_no']}\t{wo['county']}\t{wo['tower_name']}\t{job}")
    elif style == 5:
        lines.append("Where work is to be performed")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['order_no']} * {job} * {wo['tower_name']} * {wo['county']}")
    elif style == 6:
        lines.append("Jacket, ticket pages")
        for wo, job in zip(orders, jobs):
            lines.append(f"Order {wo['order_no']}")
            lines.append(f"County {wo['county']}")
            lines.append(f"Tower {wo['tower_name']}")
            lines.append(f"Job {job}")
            lines.append("----")
    elif style == 7:
        lines.append("Run sheet entries")
        for wo, job in zip(orders, jobs):
            lines.append(f"{job} :: {wo['tower_name']} :: {wo['county']} :: {wo['order_no']}")
    elif style == 8:
        lines.append("ticket_register")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['order_no']}; {job}; {wo['tower_name']}; {wo['county']}")
    else:
        lines.append("Today's tower tickets")
        for wo, job in zip(orders, jobs):
            lines.append(f"{wo['county']} | {wo['tower_name']} | {job} | {wo['order_no']}")
    return "\n".join(lines)


def zone_block(style, lat, lon):
    la = json.dumps(lat)
    lo = json.dumps(lon)
    blocks = [
        f"Mapping software export header\nDividing parallel {la}\nDividing meridian {lo}",
        f"Map export header cells\nparallel {la}\nmeridian {lo}",
        f"Header from the mapping software print\nparallel {la} / meridian {lo}",
        f"Printed map header\nmeridian {lo}\nparallel {la}",
        f"Export header footline\nLon split {lo}\nLat split {la}",
        f"Console header\nparallel {la}\nmeridian {lo}",
        f"Cover sheet grid copied from the mapping software header\nEast/west meridian {lo}\nNorth/south parallel {la}",
        f"Map header\n{la} parallel\n{lo} meridian",
        f"map_header\nparallel={la}\nmeridian={lo}",
        f"Site export header\nparallel {la}\nmeridian {lo}",
    ]
    return blocks[style]


def site_cards(style, sites, cues):
    chunks = [SITE_TITLES[style]]
    for site, cue in zip(sites, cues):
        lat = json.dumps(site["latitude"])
        lon = json.dumps(site["longitude"])
        if style == 2:
            block = [
                f"Site {site['site_id']}",
                f"Structure {site['site_name']}",
                f"County {site['county']}",
                f"Lon {lon}",
                f"Lat {lat}",
                f"Lifecycle {cue}",
            ]
        else:
            block = [
                f"Lifecycle {cue}",
                f"Lat {lat}",
                f"Structure {site['site_name']}",
                f"Lon {lon}",
                f"County {site['county']}",
                f"Site {site['site_id']}",
            ]
        chunks.append("\n".join(block))
    return "\n\n".join(chunks)


def site_block(style, sites, cues):
    if style in (2, 6):
        return site_cards(style, sites, cues)
    perm = PERMS[style]
    sep = SEPS[style]
    lines = [SITE_TITLES[style], sep.join(HEAD[key] for key in perm)]
    for site, cue in zip(sites, cues):
        vals = {
            "site_id": site["site_id"],
            "site_name": site["site_name"],
            "county": site["county"],
            "latitude": json.dumps(site["latitude"]),
            "longitude": json.dumps(site["longitude"]),
            "cue": cue,
        }
        lines.append(sep.join(vals[key] for key in perm))
    return "\n".join(lines)


def render(index, facts, cues, jobs):
    variant = index % 10
    letter = chr(ord("A") + (index % 26))
    parts = {
        "intro": INTROS[variant] + f"\nJacket {letter}",
        "tickets": order_block(variant, facts["work_orders"], jobs),
        "zone": zone_block(variant, facts["zone_split_lat"], facts["zone_split_lon"]),
        "sites": site_block(variant, facts["sites"], cues),
    }
    return "\n\n".join(parts[name] for name in SECTION_ORDER[variant]) + "\n"


def bounded(text, fact):
    start = 0
    size = len(fact)
    while True:
        found = text.find(fact, start)
        if found < 0:
            return False
        left = text[found - 1] if found else " "
        right = text[found + size] if found + size < len(text) else " "
        if not (left.isalnum() or left == "_") and not (right.isalnum() or right == "_"):
            return True
        start = found + 1


def number_bounded(text, token):
    start = 0
    size = len(token)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        left = text[found - 1] if found else " "
        right = text[found + size] if found + size < len(text) else " "
        if left not in "0123456789." and right not in "0123456789.":
            return True
        start = found + 1


def check_row(text, facts, cues):
    pairs = []
    for site, cue in zip(facts["sites"], cues):
        pair = (site["site_name"], site["county"])
        if pair in pairs:
            raise RuntimeError("duplicate site")
        pairs.append(pair)
        if cue not in CUES[site["status"]]:
            raise RuntimeError("cue")
        if not bounded(text, cue):
            raise RuntimeError("unstated cue")
        for key in ("site_id", "site_name", "county"):
            if not bounded(text, site[key]):
                raise RuntimeError("unstated site field")
        for key in ("latitude", "longitude"):
            if not number_bounded(text, json.dumps(site[key])):
                raise RuntimeError("unstated coordinate")
    for order in facts["work_orders"]:
        hits = 0
        for site in facts["sites"]:
            if site["site_name"] == order["tower_name"] and site["county"] == order["county"]:
                hits += 1
        if hits != 1:
            raise RuntimeError("order match")
        for key in ("order_no", "tower_name", "county"):
            if not bounded(text, order[key]):
                raise RuntimeError("unstated ticket field")
    for key in ("zone_split_lat", "zone_split_lon"):
        if not number_bounded(text, json.dumps(facts[key])):
            raise RuntimeError("unstated header line")
    if "expected" in text.lower():
        raise RuntimeError("expected leaked")


def fold_input(text):
    return " ".join(text.lower().split())


def rows_for(seed, count):
    draw = Draw(seed)
    folded = set()
    seen_status = set()
    rows = []
    for index in range(count):
        facts, cues, jobs = build_packet(draw, index)
        text = render(index, facts, cues, jobs)
        check_row(text, facts, cues)
        key = fold_input(text)
        if key in folded:
            raise RuntimeError("duplicate input")
        folded.add(key)
        for site in facts["sites"]:
            seen_status.add(site["status"])
        rows.append({
            "id": f"v-1346-{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    if count >= 2 and len(seen_status) < 2:
        raise RuntimeError("status variety")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
