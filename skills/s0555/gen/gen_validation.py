import argparse
import hashlib
import json

SAMPLE_NO = 555

FARMS = [
    "Adelman Bench",
    "Brooks Hollow",
    "Calder Fields",
    "Dunn Quarter",
    "Ellison Block",
    "Farrow Home",
    "Ivers Flat",
    "Lang Meadow",
    "Shah Gardens",
    "Ueda Plot",
]
CREWS = [
    "C. Adelman",
    "F. Brooks",
    "H. Ivers",
    "K. Lang",
    "M. Ortiz",
    "P. Shah",
    "R. Ueda",
    "T. Bennett",
]
RECEIVERS = [
    "GeoMark R4",
    "FieldLine 200",
    "TerraNote X2",
    "AgroFix H5",
    "SurveyLite 8",
]
SENSORS = [
    "Sentinel-2 L2A",
    "Landsat 9 OLI",
    "PlanetScope",
    "SkySat Collect",
    "Landsat 8 OLI",
]
PARCELS = [
    "Creek Quarter",
    "Mill Paddock",
    "Hill Block",
    "Orchard Piece",
    "Shelter Row",
    "Terrace Lot",
    "Valve Corner",
    "Probe Line",
    "Home Piece",
    "Bench Lot",
]
CROPS = ["corn", "soy", "wheat", "sorghum", "canola", "barley", "cotton", "millet"]
PURPOSES = [
    "soil core",
    "canopy check",
    "tile outlet",
    "valve inspection",
    "probe nest",
    "yield check",
    "stand count",
    "moisture tube",
]
DATES = [
    "4 March 2023",
    "18 June 2024",
    "9 January 2025",
    "22 April 2022",
    "7 August 2024",
    "15 October 2023",
    "3 February 2026",
    "28 May 2025",
    "11 July 2024",
    "19 September 2023",
]
ACQUIRED = [
    "March 2023",
    "June 2024",
    "January 2025",
    "April 2022",
    "August 2024",
    "October 2023",
    "February 2026",
    "May 2025",
    "July 2024",
    "September 2023",
]
P_PRE = ["MK", "GCP", "STK", "VBX", "CTL", "PRB", "YLD", "MST", "SND", "ZN"]
S_PRE = ["IMG", "RSAT", "TILE", "AQR", "SVW", "CAP", "ORB", "FRM", "MSN", "PLN"]
COUNTS = [3, 2, 4, 2, 3, 3, 2, 4, 3, 2]
PLAN = [
    ("N", "W", 41, 97),
    ("S", "W", 23, 56),
    ("N", "E", 52, 10),
    ("S", "E", 33, 148),
    ("N", "W", 45, 102),
    ("S", "E", 8, 36),
    ("N", "E", 31, 74),
    ("S", "W", 14, 63),
    ("N", "E", 0, 34),
    ("S", "W", 27, 58),
]
LEGENDS = [
    "Signed degrees: S is negative latitude and W is negative longitude.",
    "Footprint figures are signed decimal degrees; S latitudes and W longitudes are negative.",
    "Read footprint edges as signed decimal degrees, S negative on latitude and W negative on longitude.",
    "Image edges use signed decimal degrees. Treat S as a negative latitude and W as a negative longitude.",
    "The footprint grid is signed decimal degrees, where S and W carry a minus.",
    "Decimal edges are signed: a minus marks S latitude or W longitude.",
    "Scene edges are signed decimal degrees. S means negative latitude. W means negative longitude.",
    "Imagery desk signed the footprint edges; S latitudes and W longitudes are below zero.",
    "Use signed decimal degrees on every footprint. S is negative latitude. W is negative longitude.",
    "Footprints below are signed decimal degrees, S negative for latitude and W negative for longitude.",
]
TAGS = [
    "alpha",
    "bravo",
    "cedar",
    "delta",
    "ember",
    "flint",
    "grove",
    "hazel",
    "ivory",
    "juniper",
]


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def nxt(self):
        value = draw(self.seed, self.n)
        self.n += 1
        return value

    def ir(self, lo, hi):
        return lo + self.nxt() % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.ir(0, len(seq) - 1)]


def snum(value):
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def dms(deg, minute, sec, cue):
    return f"{snum(deg)} degrees {snum(minute)} minutes {snum(sec)} seconds {cue}"


def hemi_cue(value, wordy):
    words = {"N": "north", "S": "south", "E": "east", "W": "west"}
    return words[value] if wordy else value


def datum_cue(value, spaced):
    if spaced:
        return "WGS 84" if value == "WGS84" else "NAD 83"
    return value


def signed(deg, minute, sec, hemi, neg):
    value = deg + minute / 60.0 + sec / 3600.0
    if hemi == neg:
        value = -value
    return value


def bracket(value):
    lo = f"{value - 0.02:.4f}"
    hi = f"{value + 0.02:.4f}"
    if not (float(lo) < value < float(hi)):
        raise RuntimeError("footprint bracket collapsed")
    return lo, hi


def pick_sec(bag):
    whole = bag.ir(0, 59)
    if bag.ir(0, 1) == 1:
        return whole + 0.5
    return whole


def datums_for(index, count):
    base = "WGS84" if index % 2 == 0 else "NAD83"
    other = "NAD83" if base == "WGS84" else "WGS84"
    found = [base] * count
    if index % 10 in (0, 3):
        found[0] = other
    return found


def scene_sentence(scene, kind):
    a, b = scene["lat_lo"], scene["lat_hi"]
    c, d = scene["lon_lo"], scene["lon_hi"]
    core = [
        f"signed latitude between {a} and {b}, signed longitude between {c} and {d}",
        f"signed latitude between {a} and {b}; signed longitude between {c} and {d}",
        f"a signed latitude between {a} and {b} and a signed longitude between {c} and {d}",
        f"signed latitude between {a} and {b}, and signed longitude between {c} and {d}",
    ][kind % 4]
    shells = [
        f"{scene['id']} ({scene['sensor']}, cloud {scene['cloud']} percent) keeps {core}.",
        f"Capture {scene['id']} from {scene['sensor']} shows {core}, with cloud {scene['cloud']} percent.",
        f"The {scene['sensor']} frame {scene['id']} has {core}. Cloud on that frame is {scene['cloud']} percent.",
        f"Remote-sensing frame {scene['id']}, sensor {scene['sensor']}: {core}. Cloud {scene['cloud']} percent.",
    ]
    return shells[kind % 4]


def build(bag, index):
    count = COUNTS[index % len(COUNTS)]
    lat_h, lon_h, lat0, lon0 = PLAN[index % len(PLAN)]
    wordy = index % 2 == 1
    lat_cue = hemi_cue(lat_h, wordy)
    lon_cue = hemi_cue(lon_h, wordy)
    parcel0 = bag.ir(0, len(PARCELS) - 1)
    crop0 = bag.ir(0, len(CROPS) - 1)
    purpose0 = bag.ir(0, len(PURPOSES) - 1)
    sensor0 = bag.ir(0, len(SENSORS) - 1)
    pid_base = bag.ir(1000, 7999)
    sid_base = bag.ir(1000, 7999)
    chosen = datums_for(index, count)
    points = []
    for p in range(count):
        lat_deg = lat0 + p
        lon_deg = lon0 + p
        lat_min = bag.ir(0, 59)
        lon_min = bag.ir(0, 59)
        lat_sec = pick_sec(bag)
        lon_sec = pick_sec(bag)
        if index % 10 == 2 and p == 0:
            lat_min, lon_min, lat_sec, lon_sec = 0, 0, 0, 0.5
        if index % 10 == 5 and p == 0:
            lat_sec, lon_sec = 0.5, 59.5
        if index % 10 == 5 and p == 1:
            lat_sec, lon_sec = 59, 0
        points.append({
            "pid": f"{P_PRE[index % 10]}-{pid_base + p * 13}",
            "sid": f"{S_PRE[index % 10]}-{sid_base + p * 17}",
            "parcel": PARCELS[(parcel0 + p) % len(PARCELS)],
            "crop": CROPS[(crop0 + p) % len(CROPS)],
            "purpose": PURPOSES[(purpose0 + p) % len(PURPOSES)],
            "lat_d": lat_deg,
            "lat_m": lat_min,
            "lat_s": lat_sec,
            "lon_d": lon_deg,
            "lon_m": lon_min,
            "lon_s": lon_sec,
            "lat_cue": lat_cue,
            "lon_cue": lon_cue,
            "datum": chosen[p],
            "time_m": 10 + (count - 1 - p) * 7,
            "sats": 12 + p,
            "alt": 420 + p * 10,
        })
    scenes = []
    for p, point in enumerate(points):
        lat = signed(point["lat_d"], point["lat_m"], point["lat_s"], lat_h, "S")
        lon = signed(point["lon_d"], point["lon_m"], point["lon_s"], lon_h, "W")
        lat_lo, lat_hi = bracket(lat)
        lon_lo, lon_hi = bracket(lon)
        scenes.append({
            "id": point["sid"],
            "sensor": SENSORS[(sensor0 + p) % len(SENSORS)],
            "cloud": bag.ir(1, 17),
            "lat_lo": lat_lo,
            "lat_hi": lat_hi,
            "lon_lo": lon_lo,
            "lon_hi": lon_hi,
            "decoy": False,
        })
    decoy_lat = signed(lat0 + count + 6, 12, 0, lat_h, "S")
    decoy_lon = signed(lon0 + count + 6, 12, 0, lon_h, "W")
    dlat_lo, dlat_hi = bracket(decoy_lat)
    dlon_lo, dlon_hi = bracket(decoy_lon)
    scenes.append({
        "id": f"{S_PRE[index % 10]}-{sid_base + 400}",
        "sensor": SENSORS[(sensor0 + count) % len(SENSORS)],
        "cloud": bag.ir(1, 17),
        "lat_lo": dlat_lo,
        "lat_hi": dlat_hi,
        "lon_lo": dlon_lo,
        "lon_hi": dlon_hi,
        "decoy": True,
    })
    for point in points:
        lat = signed(point["lat_d"], point["lat_m"], point["lat_s"], lat_h, "S")
        lon = signed(point["lon_d"], point["lon_m"], point["lon_s"], lon_h, "W")
        hits = [
            scene for scene in scenes
            if float(scene["lat_lo"]) < lat < float(scene["lat_hi"])
            and float(scene["lon_lo"]) < lon < float(scene["lon_hi"])
        ]
        if len(hits) != 1 or hits[0]["id"] != point["sid"]:
            raise RuntimeError("scene match failed")
    order = list(range(len(scenes)))
    for cursor in range(len(order) - 1, 0, -1):
        swap = bag.ir(0, cursor)
        order[cursor], order[swap] = order[swap], order[cursor]
    shown = [scenes[at] for at in order]
    ctx = {
        "farm": bag.pick(FARMS),
        "crew": bag.pick(CREWS),
        "receiver": bag.pick(RECEIVERS),
        "date": DATES[index % 10],
        "acquired": ACQUIRED[index % 10],
        "legend": LEGENDS[index % 10],
        "tag": TAGS[index % 10],
        "points": points,
        "scenes": shown,
        "kind": index % 10,
    }
    text = render(ctx)
    facts = []
    for point in points:
        facts.append({
            "point_id": point["pid"],
            "scene_id": point["sid"],
            "lat_deg": point["lat_d"],
            "lat_min": point["lat_m"],
            "lat_sec": point["lat_s"],
            "lat_hemisphere": lat_h,
            "lon_deg": point["lon_d"],
            "lon_min": point["lon_m"],
            "lon_sec": point["lon_s"],
            "lon_hemisphere": lon_h,
            "datum": point["datum"],
        })
    return {
        "id": f"v-t555-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"points": facts},
    }


def ordered_fix(point, kind):
    lat = dms(point["lat_d"], point["lat_m"], point["lat_s"], point["lat_cue"])
    lon = dms(point["lon_d"], point["lon_m"], point["lon_s"], point["lon_cue"])
    frame = datum_cue(point["datum"], point["spaced"])
    tail = (
        f"fix time 9:{point['time_m']}:30, satellites {point['sats']}, "
        f"height {point['alt']} m, on {point['parcel']} in {point['crop']} for a {point['purpose']}"
    )
    if kind % 3 == 1:
        body = f"longitude {lon}; latitude {lat}; frame {frame}"
    elif kind % 3 == 2:
        body = f"frame {frame}; longitude {lon}; latitude {lat}"
    else:
        body = f"latitude {lat}; longitude {lon}; frame {frame}"
    return body, tail


def render(ctx):
    kind = ctx["kind"]
    for point in ctx["points"]:
        point["spaced"] = kind % 3 == 0
    sites = [
        f"{point['pid']} - {point['parcel']} - {point['crop']} - {point['purpose']}"
        for point in ctx["points"]
    ]
    fixes = sorted(ctx["points"], key=lambda item: item["time_m"])
    fix_lines = []
    for point in fixes:
        body, tail = ordered_fix(point, kind)
        fix_lines.append(f"{point['pid']}: {body}; {tail}.")
    scene_lines = [scene_sentence(scene, kind) for scene in ctx["scenes"]]
    head = (
        f"Packet {ctx['tag']} for {ctx['farm']}, survey day {ctx['date']}. "
        f"Tech {ctx['crew']}. Rover {ctx['receiver']}. Imagery acquired {ctx['acquired']}."
    )
    return RENDERERS[kind](ctx, head, sites, fix_lines, scene_lines)


def render_delivery(ctx, head, sites, fix_lines, scene_lines):
    return "\n".join([
        f"Flight contractor delivery log. {head}",
        ctx["legend"],
        "Stake register for the map layer. Keep this order when identifying coordinates.",
        *sites,
        "Rover printout, stored by fix time rather than map-layer order.",
        *fix_lines,
        "Remote-sensing images delivered with this packet. One neighbouring pass covers no stake.",
        *scene_lines,
        "Identify the spatial coordinate of every register stake from the rover printout and the remote-sensing image whose footprint contains the stake.",
    ])


def render_codebook(ctx, head, sites, fix_lines, scene_lines):
    rows = []
    for point in sorted(ctx["points"], key=lambda item: item["time_m"]):
        rows.append(", ".join([
            point["pid"],
            dms(point["lon_d"], point["lon_m"], point["lon_s"], point["lon_cue"]),
            dms(point["lat_d"], point["lat_m"], point["lat_s"], point["lat_cue"]),
            datum_cue(point["datum"], point["spaced"]),
            f"9:{point['time_m']}:30",
            str(point["sats"]),
            str(point["alt"]),
            point["parcel"],
            point["crop"],
            point["purpose"],
        ]))
    return "\n".join([
        f"Raw rover file plus codebook. {head}",
        "Codebook: each rover row is separated by a comma and a space. Columns are stake, longitude reading, latitude reading, frame, fix time, satellites, height meters, parcel, crop, purpose. A reading is degrees, then minutes, then seconds, then the side.",
        "Scene lines name the image, the sensor, cloud percent, and the signed footprint.",
        ctx["legend"],
        "Map-layer order, which is not the rover-file order:",
        *sites,
        "Rover file:",
        *rows,
        "Scene file, including one neighbouring pass that holds none of the stakes:",
        *scene_lines,
        "From the rover file and the scene file, identify each stake spatial coordinate and the remote-sensing image that covers it.",
    ])


def render_radio(ctx, head, sites, fix_lines, scene_lines):
    calls = []
    for point in sorted(ctx["points"], key=lambda item: item["time_m"]):
        body, tail = ordered_fix(point, ctx["kind"])
        calls.append(f"9:{point['time_m']}:30 {ctx['crew']}: stake {point['pid']} occupied. {body}. {tail}.")
    return "\n".join([
        f"Cab radio net, transcribed for the imagery desk. {head}",
        ctx["legend"],
        "Agronomist register, map-layer order:",
        *sites,
        "Calls came off the rover in time order.",
        *calls,
        "Imagery clerk read these remote-sensing frames, one of them a neighbouring pass:",
        *scene_lines,
        "The agronomist needs each stake spatial coordinate, taken from the cab GPS calls and the remote-sensing footprint that holds it.",
    ])


def render_handover(ctx, head, sites, fix_lines, scene_lines):
    return "\n".join([
        f"Shift handover to the GIS seat. {head}",
        "I left the stake register in map-layer order, the rover dump in time order, and the remote-sensing frames in the sleeve.",
        ctx["legend"],
        "Register:",
        *sites,
        "Rover dump:",
        *fix_lines,
        "Sleeve of remote-sensing frames. The extra frame is a neighbouring pass.",
        *scene_lines,
        "Please identify spatial coordinates for the register, using the GPS handoff and the remote-sensing frames.",
    ])


def render_bench(ctx, head, sites, fix_lines, scene_lines):
    blocks = []
    for at, point in enumerate(ctx["points"], start=1):
        body, tail = ordered_fix(point, ctx["kind"])
        blocks.append(
            f"Bench block {at}. Stake {point['pid']} belongs in map-layer position {at}. GPS occupation: {body}. {tail}."
        )
    return "\n".join([
        f"Soil-lab bench sheet tied to a multispectral flight. {head}",
        ctx["legend"],
        "Blocks follow the map-layer order.",
        *blocks,
        "Flight frames sitting with the sheet. One frame is only a neighbouring pass.",
        *scene_lines,
        "Bench result wanted: spatial coordinates for each stake, identified from the GPS block and the remote-sensing footprint.",
    ])


def render_gcp(ctx, head, sites, fix_lines, scene_lines):
    return "\n".join([
        f"Drone ground-control tie sheet. {head}",
        "Control points were occupied with GPS and must be identified against the remote-sensing captures.",
        ctx["legend"],
        "Control order for the orthomosaic, top to bottom:",
        *sites,
        "GPS occupations arrived from the receiver in time order:",
        *fix_lines,
        "Captures in the flight folder. One capture does not contain a control point.",
        *scene_lines,
        "Tie-sheet goal: identify the spatial coordinate of each ground point from the GPS occupation and the remote-sensing capture that contains it.",
    ])


def render_ticket(ctx, head, sites, fix_lines, scene_lines):
    lines = []
    for at, point in enumerate(ctx["points"], start=1):
        lines.append(
            f"Service line {at}, map-layer rank {at}: stake {point['pid']} at {point['parcel']}, crop {point['crop']}, job {point['purpose']}."
        )
    return "\n".join([
        f"Survey services ticket, no prices on this copy. {head}",
        ctx["legend"],
        "Lines in map-layer order:",
        *lines,
        "GPS proof, printed in fix-time order from the rover:",
        *fix_lines,
        "Remote-sensing footprint list clipped to the ticket. One frame is a neighbouring pass.",
        *scene_lines,
        "Ticket purpose: identify spatial coordinates of the listed stakes using the GPS occupation lines and the remote-sensing footprint list.",
    ])


def render_offices(ctx, head, sites, fix_lines, scene_lines):
    return "\n".join([
        f"Two-office staple: cab note on the front, imagery desk note behind it. {head}",
        "Front office, cab. Map-layer order of stakes:",
        *sites,
        "GPS notes copied off the receiver in the order the fixes were stored:",
        *fix_lines,
        "Back office, imagery desk.",
        ctx["legend"],
        "Frames on the desk, one of them flown for the neighbouring tract:",
        *scene_lines,
        "Cab office and imagery office together: identify each stake spatial coordinate from the GPS note and the remote-sensing footprint.",
    ])


def render_daybook(ctx, head, sites, fix_lines, scene_lines):
    entries = []
    for point in sorted(ctx["points"], key=lambda item: item["time_m"]):
        body, tail = ordered_fix(point, ctx["kind"])
        entries.append(
            f"Entry at 9:{point['time_m']}:30. Walked {point['parcel']} for a {point['purpose']} in {point['crop']}. "
            f"Stake {point['pid']} GPS read {body}. {tail}."
        )
    return "\n".join([
        f"Day book from the field truck. {head}",
        "The map layer wants the stakes in this order, which is not the order they were walked:",
        *sites,
        *entries,
        "That evening the remote-sensing pass list was pasted into the book.",
        ctx["legend"],
        *scene_lines,
        "A neighbouring pass is in the list and contains none of the stakes walked today.",
        "Day-book task: identify spatial coordinates from the GPS entries and the remote-sensing passes.",
    ])


def render_checklist(ctx, head, sites, fix_lines, scene_lines):
    checks = []
    for at, point in enumerate(ctx["points"], start=1):
        checks.append(
            f"Box {at} checked. Map-layer stake {point['pid']} is on {point['parcel']} for {point['purpose']} ({point['crop']})."
        )
    return "\n".join([
        f"Truck checklist filled before leaving the tract. {head}",
        ctx["legend"],
        "Checked stakes, map-layer order:",
        *checks,
        "GPS lines copied from the receiver screen, time order:",
        *fix_lines,
        "Remote-sensing images the co-op had already pulled. One image is the neighbouring tract.",
        *scene_lines,
        "Truck checklist close-out: identify each stake spatial coordinate using the GPS lines and the remote-sensing images.",
    ])


RENDERERS = [
    render_delivery,
    render_codebook,
    render_radio,
    render_handover,
    render_bench,
    render_gcp,
    render_ticket,
    render_offices,
    render_daybook,
    render_checklist,
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    bag = Bag(args.seed)
    rows = [build(bag, index) for index in range(args.per_task)]
    seen = set()
    for row in rows:
        key = " ".join(row["input"].split()).lower()
        if key in seen:
            raise RuntimeError("duplicate input")
        seen.add(key)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
