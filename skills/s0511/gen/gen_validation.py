#!/usr/bin/env python3
"""Blind validation cases for cartographic map, graph, and diagram jobs."""
import argparse
import hashlib
import json
import sys

PLACES = [
    "Alder", "Birch", "Cedar", "Drake", "Fern", "Granite", "Harbor", "Iris",
    "Juniper", "Kestrel", "Larch", "Mesa", "Otter", "Pebble", "Quarry",
    "Redwood", "Sage", "Timber", "Upland", "Vesper", "Willow", "Yarrow",
    "Bramble", "Cobble", "Fennel", "Harrow", "Linden", "Maple", "Poppy", "Sumac",
]
LANDS = [
    "Creek", "Ridge", "Bay", "Ford", "Saddle", "Basin", "Bluff", "Marsh",
    "Knob", "Hollow", "Canyon", "Lake", "Point", "Flat", "Gulch", "Prairie",
    "Summit", "Cove", "Delta", "Brook", "Swale", "Heath", "Grove", "Reach", "Vale",
]
KINDS = [
    "Trail Map", "Survey Sheet", "Quadrangle", "Route Map", "Index Sheet",
    "Contour Plate", "Field Sheet", "Atlas Plate", "Site Map", "Profile Sheet",
]
FIRST = [
    "Camp", "Pier", "Cliff", "Quarry", "Pine", "Oak", "Mill", "Tank", "Bench",
    "Spur", "Bridge", "Cairn", "Well", "Tower", "Landing", "Spring", "Round",
    "Little", "Upper", "Lower", "Dry", "Red", "Blue", "Gold", "Ash", "Elm",
    "Birch", "Cedar", "Alder", "Willow",
]
SECOND = [
    "Ridge Gauge", "Ford Mark", "Beacon Post", "Gate House", "Saddle Mark",
    "Tank Site", "Spur Point", "Tower Base", "Wellhead", "Bridge Pier",
    "Landing Stage", "Cairn Top", "Knob Mark", "Spring Box", "Bench Mark",
    "Overlook", "Crossing", "Flats Mark", "Hollow Rim", "Summit Post",
]
SCALES = [
    1000, 2000, 2500, 5000, 10000, 12000, 15000, 20000, 24000, 25000,
    31680, 40000, 48000, 50000, 63360, 100000, 125000, 200000, 250000, 500000,
]
CONTOURS = [5, 10, 15, 20, 25, 40, 50, 80, 100]
QUADS = [("west", "north"), ("east", "south"), ("east", "north"), ("west", "south")]
COUNTS = [3, 6, 4, 5, 3, 4, 5, 6, 4, 5]
CUES = {
    "east": "East",
    "west": "West",
    "north": "North",
    "south": "South",
    "east_l": "E",
    "west_l": "W",
    "north_l": "N",
    "south_l": "S",
}
CUE_TOKENS = {"East", "West", "North", "South", "E", "W", "N", "S"}
FACT_KEYS = [
    "map_title", "original_scale_denominator", "new_scale_denominator",
    "route_length_mm", "contour_interval_m", "stations",
]
ST_KEYS = [
    "name", "lon_deg", "lon_min", "lon_hemisphere", "lat_deg", "lat_min",
    "lat_hemisphere", "elevation_m",
]
HEADERS = [
    ("COUNTY MAPPING DESK", "Compilation request"),
    ("REVISION TICKET", "Plate room"),
    ("PRINT JACKET", "Night shift"),
    ("NOTE TO THE COMPILATION LEAD", "Office copy"),
    ("WORKSTATION LOG", "Geographics unit"),
    ("ATLAS DESK MEMO", "Inset desk"),
    ("FIELD PACKET", "Sheet work"),
    ("GRAPH BENCH", "Profile job"),
    ("CONTROL NET", "Survey archive"),
    ("PRODUCTION CARD", "Scribing room"),
]
JOB = [
    "Create the map and create the graph",
    "Please modify the map and modify the diagram",
    "Please modify the map and modify the graph",
    "Create the map and create the diagram",
    "Please modify the map and create the graph",
    "Create the map and please modify the diagram",
    "Please modify the map and create the diagram",
    "Create the map and please modify the graph",
    "Please modify the map and modify the diagram",
    "Create the map and create the graph",
]
EXTRA = [
    "Add it to the graphs for this quadrangle",
    "Match it to the other diagrams in the folder",
    "Replace that graph among the graphs already on file",
    "It will sit with the other maps of the district",
    "",
    "",
    "Add that diagram to the diagrams for the report",
    "",
    "",
    "",
]
PURPOSE = [
    "Ink the neatline before the control is plotted and leave room for the graph under the lower margin",
    "Pull the existing film and correct the plate rather than cutting a blank",
    "The night shift reprints the jacket after the graph is updated",
    "Send the diagram to the compilation lead with the new sheet",
    "The geographics unit keeps the collar notes with the graph",
    "The inset desk will correct the diagram against this memo",
    "The field packet replaces the old collar and adds the diagram",
    "The profile on the graph bench has to match the revised heights",
    "Archive the control net with the diagram after the map is corrected",
    "The scribing room cuts the graph only after the map collar is approved",
]
SOFT = [
    "Work on the geographical information software and use the digitizing table as related equipment",
    "Run it on the geographical information software and use the drum plotter as related equipment",
    "Load the geographical information software and use the light table as related equipment",
    "Compile in the geographical information software and use the coordinatograph as related equipment",
    "Edit on the geographical information software and use the inkjet plotter as related equipment",
    "Draw in the geographical information software and use the vacuum frame as related equipment",
    "Bring it up in the geographical information software and use the stereo plotter as related equipment",
    "Open the geographical information software and use the bar scale wheel as related equipment",
    "Process it in the geographical information software and use the pen plotter as related equipment",
    "Scribe from the geographical information software and use the scribing table as related equipment",
]
PRIN = [
    "Apply principles of cartography to coordinate systems and to the topography and the map scales",
    "On this ticket principles of cartography govern the coordinate system and the topography and the map scales",
    "Keep principles of cartography in force for the coordinate system and the topography and the map scales",
    "The job uses principles of cartography for the coordinate system and the topography and the map scales",
    "Check principles of cartography before any edit to the coordinate system or the topography or the map scales",
    "Staff apply principles of cartography to the coordinate system and the topography and the map scales",
    "Use principles of cartography when setting the coordinate system and the topography and the map scales",
    "Here principles of cartography decide the coordinate system and the topography and the map scales",
    "Record principles of cartography for the coordinate system and the topography and the map scales",
    "The card follows principles of cartography for the coordinate system and the topography and the map scales",
]
GRAT = [
    "The coordinate system is the geographic graticule",
    "Keep the geographic graticule as the coordinate system",
    "Leave the coordinate system on the geographic graticule",
    "The geographic graticule is the coordinate system to plot",
    "Coordinate system on the collar is the geographic graticule",
    "Retain the coordinate system of the geographic graticule",
    "Enter longitude and latitude in the coordinate system of the geographic graticule",
    "The map and the graph share a coordinate system on the geographic graticule",
    "Record the coordinate system as the geographic graticule",
    "The coordinate system stays the geographic graticule",
]
TITLE_LABEL = [
    "Open a sheet named",
    "Plate title",
    "Title block",
    "Finished title",
    "Job title",
    "Title line",
    "Letter the title",
    "Profile title",
    "Sheet name to certify",
    "Title to scribe",
]
STATION_LABEL = [
    "Control read into the sheet",
    "Station register",
    "Control used for the sheet",
    "Stations in traverse order",
    "Station block",
    "Station list",
    "Positions follow",
    "Heights in station order",
    "Listed control",
    "Stations to scribe",
]
ORDER_LINE = [
    "Take the stations in the order listed",
    "Keep the station order as written",
    "Plot the stations from top to bottom",
    "The traverse order below is the plot order",
    "Read the station block from top to bottom",
    "Station list order is the sheet order",
    "Enter the positions in the order given",
    "Heights stay in station order",
    "The control net is listed in order",
    "Scribe the stations in the order shown",
]
ORIG_LINE = [
    "The source map scale is 1 : {n}",
    "The cabinet map scale is 1 : {n}",
    "Existing map scale 1 : {n}",
    "The field sketch map scale is 1 : {n}",
    "Source map scale 1 : {n}",
    "Old map scale 1 : {n}",
    "Contact print map scale 1 : {n}",
    "From map scale 1 : {n} on the source map",
    "Traverse sketch map scale 1 : {n}",
    "Office copy map scale 1 : {n}",
]
NEW_LINE = [
    "The published map scale is 1 : {n}",
    "The press map scale is 1 : {n}",
    "Requested map scale 1 : {n}",
    "Please publish at map scale 1 : {n}",
    "Revised map scale 1 : {n}",
    "New map scale 1 : {n}",
    "Replacement map scale 1 : {n}",
    "To map scale 1 : {n} on the finished map",
    "Requested map scale 1 : {n}",
    "Reissue map scale 1 : {n}",
]
ROUTE_LINE = [
    "The route measures {n} millimetres on the source sheet",
    "Route length scaled on the current film is {n} millimetres",
    "Plotted route {n} millimetres",
    "The plotted route comes to {n} millimetres",
    "Measured route {n} millimetres",
    "The route in millimetres on the old art is {n}",
    "The route was compassed as {n} millimetres",
    "Use {n} millimetres as the route length from the existing map",
    "The route runs {n} millimetres between the end ticks",
    "Route measurement {n} millimetres",
]
CONT_LINE = [
    "Topography uses a contour interval of {n} metres",
    "Keep the topography on a contour interval of {n} metres",
    "The topography is contoured every {n} metres",
    "Draw topography at a contour interval of {n} metres",
    "Topography remains a {n} metre contour interval",
    "Contour interval for the topography is {n} metres",
    "Set topography contours {n} metres apart",
    "The topography interval is {n} metres",
    "Topography on this sheet is a {n} metre contour interval",
    "Reproduce the topography with contours spaced {n} metres",
]
CLOSE = [
    "Build the graph from the station elevations once the map frame is in place",
    "Revise the diagram from these elevations after the map work",
    "The graph takes its heights from the same elevations as the map",
    "Draft the diagram beside the map neatline",
    "Create the graph under the map collar",
    "Adjust the diagram so it matches the map",
    "Place the new diagram under the map",
    "Modify the graph so the profile matches the map",
    "File the diagram with the map",
    "Cut the graph after the map collar is scribed",
]
BASE_ORDERS = [
    ["header", "sub", "job", "extra", "soft", "prin", "grat", "title", "stations", "orig", "new", "route", "cont", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "route", "title", "cont", "grat", "stations", "orig", "new", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "orig", "new", "route", "cont", "grat", "stations", "title", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "new", "orig", "route", "cont", "grat", "stations", "title", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "title", "grat", "orig", "new", "cont", "route", "stations", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "stations", "cont", "route", "orig", "new", "grat", "title", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "cont", "grat", "stations", "route", "orig", "new", "title", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "title", "grat", "stations", "orig", "new", "route", "cont", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "stations", "title", "new", "orig", "route", "cont", "grat", "close"],
    ["header", "sub", "job", "extra", "soft", "prin", "title", "new", "orig", "cont", "route", "grat", "stations", "close"],
]
NEEDLES = [
    "Create", "modify", "maps", "graphs", "diagrams",
    "geographical information software", "related equipment",
    "principles of cartography", "coordinate system", "coordinate systems",
    "longitude", "latitude", "elevation", "topography", "map scale", "map scales",
]


def mix(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


class Draws:
    def __init__(self, seed, row):
        self.seed = seed
        self.cursor = row * 100000

    def take(self):
        seed = self.seed
        n = self.cursor
        self.cursor += 1
        return mix(seed, n)

    def span(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)

    def pick(self, options):
        return options[self.take() % len(options)]


def plain(text):
    if not text or text.strip() != text or "  " in text:
        return False
    for ch in text:
        if not (ch.isascii() and (ch.isalnum() or ch == " ")):
            return False
    return True


def make_title(draws, used):
    for _ in range(400):
        title = draws.pick(PLACES) + " " + draws.pick(LANDS) + " " + draws.pick(KINDS)
        if title not in used:
            used.add(title)
            return title
    raise SystemExit("title space exhausted")


def make_names(draws, count, title):
    names = []
    guard = 0
    while len(names) < count:
        guard += 1
        if guard > 800:
            raise SystemExit("name space exhausted")
        name = draws.pick(FIRST) + " " + draws.pick(SECOND)
        if name in names or name in title or title in name:
            continue
        if any(name in other or other in name for other in names):
            continue
        names.append(name)
    return names


def build_facts(seed, row, used_titles):
    draws = Draws(seed, row)
    k = row % 10
    title = make_title(draws, used_titles)
    count = COUNTS[k]
    names = make_names(draws, count, title)
    original = SCALES[draws.take() % len(SCALES)]
    new = SCALES[draws.take() % len(SCALES)]
    if k == 0:
        original, new = 1000, 500000
    elif k == 1:
        original, new = 500000, 1000
    elif k == 2:
        new = original
    elif new == original:
        new = SCALES[(SCALES.index(original) + 1) % len(SCALES)]
    route = draws.span(10, 900)
    if k == 0:
        route = 10
    elif k == 1:
        route = 900
    contour = CONTOURS[draws.take() % len(CONTOURS)]
    if k == 0:
        contour = 5
    elif k == 1:
        contour = 100
    flip = mix(seed, 10**12 + 3) % 4
    base_lon, base_lat = QUADS[(row + flip) % 4]
    stations = []
    for j, name in enumerate(names):
        lon_deg = draws.span(1, 179)
        lon_min = draws.span(1, 59)
        lat_deg = draws.span(1, 79)
        lat_min = draws.span(1, 59)
        elev = draws.span(5, 4500)
        lon_h = base_lon
        lat_h = base_lat
        if j == count - 1 and k == 4:
            lon_h = "east" if lon_h == "west" else "west"
        if j == count - 1 and k == 5:
            lat_h = "north" if lat_h == "south" else "south"
        if j == 0 and k == 0:
            lon_deg, lon_min, lat_deg, lat_min, elev = 1, 1, 1, 1, 5
        if j == 0 and k == 1:
            lon_deg, lon_min, lat_deg, lat_min, elev = 179, 59, 79, 59, 4500
        stations.append({
            "name": name,
            "lon_deg": lon_deg,
            "lon_min": lon_min,
            "lon_hemisphere": lon_h,
            "lat_deg": lat_deg,
            "lat_min": lat_min,
            "lat_hemisphere": lat_h,
            "elevation_m": elev,
        })
    return {
        "map_title": title,
        "original_scale_denominator": original,
        "new_scale_denominator": new,
        "route_length_mm": route,
        "contour_interval_m": contour,
        "stations": stations,
    }


def ensure_coverage(facts_list):
    specs = (
        ("lon_hemisphere", ("east", "west")),
        ("lat_hemisphere", ("north", "south")),
    )
    for key, options in specs:
        seen = {st[key] for facts in facts_list for st in facts["stations"]}
        if len(seen) >= 2 or not facts_list:
            continue
        missing = options[0] if options[0] not in seen else options[1]
        facts_list[0]["stations"][-1][key] = missing


def cue_pair(st, style):
    if style == "word":
        return CUES[st["lon_hemisphere"]], CUES[st["lat_hemisphere"]]
    return CUES[st["lon_hemisphere"] + "_l"], CUES[st["lat_hemisphere"] + "_l"]


def station_block(st, style, layout):
    lon_c, lat_c = cue_pair(st, style)
    name = st["name"]
    unit_d, unit_m = ("degrees", "minutes") if layout % 2 == 0 else ("deg", "min")
    lon = "longitude " + str(st["lon_deg"]) + " " + unit_d + " " + str(st["lon_min"]) + " " + unit_m + " " + lon_c
    lat = "latitude " + str(st["lat_deg"]) + " " + unit_d + " " + str(st["lat_min"]) + " " + unit_m + " " + lat_c
    el = "elevation " + str(st["elevation_m"]) + " metres"
    if layout == 0:
        return "\n".join([name, lon, lat, el])
    if layout == 1:
        return name + " " + el + " " + lat + " " + lon
    if layout == 2:
        return name + " / " + lon + " / " + lat + " / " + el
    if layout == 3:
        return name + " is " + lon + " and " + lat + " and " + el
    if layout == 4:
        return name + " ; " + lon + " ; " + lat + " ; " + el
    if layout == 5:
        return name + " " + lat + " " + lon + " " + el
    if layout == 6:
        return "\n".join([name, el, lon, lat])
    if layout == 7:
        return name + " stands at " + el + " and " + lat + " and " + lon
    if layout == 8:
        return "\n".join(["Station " + name, lon, lat, el])
    return name + " " + lon + " " + lat + " " + el


def render(facts, row):
    k = row % 10
    style = "word" if k % 2 == 0 else "letter"
    blocks = [station_block(st, style, k) for st in facts["stations"]]
    parts = {
        "header": HEADERS[k][0],
        "sub": HEADERS[k][1],
        "purpose": PURPOSE[k],
        "job": JOB[k],
        "extra": EXTRA[k],
        "soft": SOFT[k],
        "prin": PRIN[k],
        "grat": GRAT[k],
        "title": TITLE_LABEL[k] + "\n" + facts["map_title"],
        "stations": STATION_LABEL[k] + "\n" + ORDER_LINE[k] + "\n\n" + "\n\n".join(blocks),
        "orig": ORIG_LINE[k].format(n=facts["original_scale_denominator"]),
        "new": NEW_LINE[k].format(n=facts["new_scale_denominator"]),
        "route": ROUTE_LINE[k].format(n=facts["route_length_mm"]),
        "cont": CONT_LINE[k].format(n=facts["contour_interval_m"]),
        "close": CLOSE[k],
    }
    chunks = []
    for key in BASE_ORDERS[k]:
        if key == "sub":
            chunks.append(parts["sub"])
            chunks.append(parts["purpose"])
            continue
        text = parts[key]
        if text:
            chunks.append(text)
    return "\n\n".join(chunks)


def tokens(text):
    return text.split()


def has_phrase(text, phrase):
    words = tokens(text)
    parts = phrase.split()
    span = len(parts)
    if span == 0 or len(words) < span:
        return False
    for i in range(len(words) - span + 1):
        if words[i:i + span] == parts:
            return True
    return False


def digit_fold(text):
    out = []
    prev = False
    for ch in text:
        if ch.isdigit():
            if not prev:
                out.append("0")
            prev = True
        else:
            prev = False
            out.append(ch)
    return " ".join("".join(out).split())


def skeleton(text, facts):
    names = [facts["map_title"]] + [st["name"] for st in facts["stations"]]
    names.sort(key=len, reverse=True)
    for name in names:
        text = text.replace(name, "NAME")
    return digit_fold(text)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def audit_row(row, problems):
    if set(row) != {"id", "sample_no", "input", "facts"}:
        problems.append("row keys")
        return
    ident = row["id"]
    body = ident[2:] if ident.startswith("v-") else ""
    if (not ident.startswith("v-")) or (not body) or len(body) > 40 or any(
        ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-" for ch in body
    ):
        problems.append(ident + " id")
    if row["sample_no"] != 511:
        problems.append(ident + " sample")
    facts = row["facts"]
    if list(facts) != FACT_KEYS:
        problems.append(ident + " fact keys")
        return
    title = facts["map_title"]
    if not isinstance(title, str) or not plain(title):
        problems.append(ident + " title")
    text = row["input"]
    if not isinstance(text, str) or not text.strip():
        problems.append(ident + " empty input")
        return
    for key, lo, hi in (
        ("original_scale_denominator", 1000, 500000),
        ("new_scale_denominator", 1000, 500000),
        ("route_length_mm", 10, 900),
        ("contour_interval_m", 5, 100),
    ):
        value = facts[key]
        if not is_int(value) or value < lo or value > hi:
            problems.append(ident + " bad " + key)
        elif str(value) not in tokens(text):
            problems.append(ident + " number missing " + key)
    if not has_phrase(text, title):
        problems.append(ident + " title missing")
    stations = facts["stations"]
    if not isinstance(stations, list) or not 3 <= len(stations) <= 6:
        problems.append(ident + " station count")
        return
    glued = [tok for tok in tokens(text) if any(ch.isdigit() for ch in tok) and not tok.isdigit()]
    if glued:
        problems.append(ident + " glued")
    wanted = []
    style = "word" if int(ident.rsplit("-", 1)[-1]) % 2 == 0 else "letter"
    for st in stations:
        if list(st) != ST_KEYS:
            problems.append(ident + " station keys")
            continue
        if not isinstance(st["name"], str) or not plain(st["name"]):
            problems.append(ident + " station name")
        if not has_phrase(text, st["name"]):
            problems.append(ident + " name missing")
        for key, lo, hi in (
            ("lon_deg", 1, 179), ("lon_min", 1, 59), ("lat_deg", 1, 79),
            ("lat_min", 1, 59), ("elevation_m", 5, 4500),
        ):
            value = st[key]
            if not is_int(value) or value < lo or value > hi:
                problems.append(ident + " bad " + key)
            elif str(value) not in tokens(text):
                problems.append(ident + " missing " + key)
        if st["lon_hemisphere"] not in ("east", "west") or st["lat_hemisphere"] not in ("north", "south"):
            problems.append(ident + " hemi")
        wanted.extend(cue_pair(st, style))
    got = [tok for tok in tokens(text) if tok in CUE_TOKENS]
    if sorted(got) != sorted(wanted):
        problems.append(ident + " cues")


def audit_batch(rows):
    problems = []
    folded = set()
    wording = {}
    skel = {}
    lons = set()
    lats = set()
    for row in rows:
        audit_row(row, problems)
        key = " ".join(row["input"].lower().split())
        if key in folded:
            problems.append(row["id"] + " duplicate input")
        folded.add(key)
        word = digit_fold(row["input"])
        wording[word] = wording.get(word, 0) + 1
        sk = skeleton(row["input"], row["facts"])
        skel[sk] = skel.get(sk, 0) + 1
        for st in row["facts"]["stations"]:
            lons.add(st["lon_hemisphere"])
            lats.add(st["lat_hemisphere"])
    if rows and (len(lons) < 2 or len(lats) < 2):
        problems.append("enum coverage")
    limit = len(rows) / 2
    if any(count > limit for count in wording.values()):
        problems.append("wording shared")
    if any(count > limit for count in skel.values()):
        problems.append("skeleton shared")
    if len(skel) < min(len(rows), 10):
        problems.append("skeleton variety")
    if rows:
        blob = "\n".join(row["input"] for row in rows)
        for needle in NEEDLES:
            if needle not in blob:
                problems.append("missing " + needle)
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        problems.append("duplicate ids")
    return problems


def rows_for(seed, count):
    used = set()
    facts_list = [build_facts(seed, i, used) for i in range(count)]
    ensure_coverage(facts_list)
    rows = []
    for i, facts in enumerate(facts_list):
        rows.append({
            "id": "v-t511-" + f"{i:02d}",
            "sample_no": 511,
            "input": render(facts, i),
            "facts": facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write("per-task must be non-negative\n")
        sys.exit(2)
    rows = rows_for(args.seed, args.per_task)
    problems = audit_batch(rows)
    if problems:
        sys.stderr.write("\n".join(problems) + "\n")
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
