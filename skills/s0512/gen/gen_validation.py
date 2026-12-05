import argparse
import hashlib
import json
import sys

SAMPLE_NO = 512

REGIONS = (
    "Kedron Parish",
    "Sable Reach",
    "Holt Mesa",
    "Ivy Basin",
    "North Calder",
    "Quill Harbor",
    "Red Granite",
    "Elm Fork",
    "Plover Flats",
    "West Lumen",
)
PUBS = (
    "Cedar Assessor Desk",
    "Harbor Map Office",
    "Inland Survey Co",
    "Ridge Soil Unit",
    "Canal Water Desk",
    "Depot Archive",
    "Prairie Wildlife Desk",
    "Port Authority Maps",
    "Civic Planning Desk",
    "Campus Map Lab",
    "River Flood Desk",
    "Timber Inventory Desk",
)
THEMES = (
    "Parcels",
    "Building Footprints",
    "Address Points",
    "Hydrography",
    "Land Cover",
    "Road Centerlines",
    "Elevation Surface",
    "Wetland Stands",
    "Soil Polygons",
    "Transit Stops",
    "Zoning Districts",
    "Canopy Height",
    "Shoreline",
    "Trail Network",
    "Storm Drains",
    "Census Blocks",
)
EXTRAS = ("", "Upper", "Lower", "Inner", "Central", "East")
NONPDF = ("shapefile", "geodatabase", "geotiff", "csv_points")
BUDGETS = (0, 350, 400, 750, 800, 1200, 1800, 2500, 5000, 6400)
COUNTS = (4, 5, 6, 4, 4, 5, 6, 4, 5, 4)
MARKS = (
    "amber", "birch", "cobalt", "dune", "ember", "flint",
    "grove", "hazel", "iris", "juniper", "kelp", "larch",
)
KEYS = ("name", "publisher", "format", "coverage", "year", "access", "price")
LABEL_ROWS = (
    ("Layer name", "Produced by", "Container", "Footprint", "Vintage", "Release path", "Charge"),
    ("Holding title", "Steward", "File type", "Extent note", "Compiled", "How to obtain", "Invoice"),
    ("Entry title", "Agency", "Medium", "Map extent", "Stamp", "Availability", "Fee"),
    ("Catalog title", "Office", "Product", "Area check", "Flown", "Acquisition", "Sticker"),
    ("Dataset title", "Publisher shop", "Storage", "Place check", "Season", "Get path", "Levy"),
    ("Layer title", "Cited org", "Package", "Spread", "Edition", "Path", "Bill"),
    ("Record title", "Desk", "Wrapper", "Locale", "Survey", "Channel", "Quote"),
    ("Item title", "Bureau", "Bundle", "Zone", "Capture", "Route", "Ask"),
    ("Sheet title", "House", "Vessel", "Reach", "Cycle", "Gate", "Tab"),
    ("Work title", "Unit", "Sleeve", "Locale mark", "Origin", "Lane", "Slip"),
)
ORDERS = (
    ("publisher", "format", "year", "name", "access", "coverage", "price"),
    ("price", "coverage", "publisher", "access", "year", "format", "name"),
    ("format", "name", "price", "coverage", "publisher", "year", "access"),
    ("access", "year", "name", "price", "format", "publisher", "coverage"),
    ("coverage", "access", "name", "publisher", "price", "year", "format"),
    ("year", "publisher", "coverage", "name", "price", "access", "format"),
    ("name", "coverage", "access", "format", "price", "publisher", "year"),
    ("publisher", "name", "price", "year", "coverage", "access", "format"),
)
FORMAT_CUES = {
    "shapefile": ("Shapefile",),
    "geodatabase": ("File geodatabase",),
    "geotiff": ("GeoTIFF",),
    "csv_points": ("CSV points",),
    "pdf_map": ("PDF map", "scanned PDF map"),
}
COVER_CUES = {
    "inside_area": ("Inside project area",),
    "outside_area": ("Outside project area",),
}
ACCESS_CUES = {
    "open_download": ("Open download", "free public download"),
    "on_request": ("Request form", "data request"),
    "paid": ("Fee required", "paid license"),
    "restricted": ("Restricted", "agency staff only"),
}
BANNERS = (
    "CLEARINGHOUSE EXTRACT",
    "DATA CALL REPLY",
    "MAP DESK PACKET",
    "LIBRARY PULL LIST",
    "PROCUREMENT ATTACHMENT",
    "COORDINATOR NOTE",
    "HOLDINGS REGISTER",
    "ACQUISITION PACKET",
    "SURVEY FILE NOTE",
    "CATALOG PRINTOUT",
)
PURPOSES = (
    "Locate existing geographic databases in the extract below and obtain each one the note allows.",
    "The geographer has to locate existing geographic databases and obtain the ones the note permits.",
    "Job order: locate existing geographic databases, then obtain each allowed holding.",
    "Please locate existing geographic databases from this catalog and obtain them when the note allows.",
    "Assignment for the map desk: locate existing geographic databases and obtain those the note accepts.",
    "Clearinghouse task: locate existing geographic databases listed here and obtain each permitted one.",
    "Field note: locate existing geographic databases and obtain the holdings this note allows.",
    "Desk order: locate existing geographic databases in the packet and obtain every one the note allows.",
    "The survey chief asks the desk to locate existing geographic databases and obtain them under this note.",
    "Action on this packet: locate existing geographic databases and obtain the allowed ones.",
)
REG_LINES = (
    "The requirement note names the project study area as {r}.",
    "Kickoff note study area: {r}.",
    "Project study area written on the note is {r}.",
    "Work is confined to {r}.",
    "The note draws the job inside {r}.",
    "Study polygon named on the note: {r}.",
    "All holdings are judged against {r}.",
    "The assignment sheet lists the area {r}.",
    "Map the job for {r}.",
    "Requirement sheet area name: {r}.",
)
YEAR_LINES = (
    "Accept a layer dated {y} or any later season.",
    "A stamp from {y} is acceptable, and so is any newer stamp.",
    "Keep a holding compiled in {y} or a later season.",
    "The oldest stamp the note allows is the season {y}.",
    "Use a vintage at the season {y} or newer.",
    "A layer from the season {y} still qualifies, as does anything newer.",
    "Earliest season on the note: {y}.",
    "The desk may take a layer whose stamp shows {y} or a later figure.",
    "Qualified seasons begin at {y}.",
    "The note welcomes the season {y} and every season after it.",
)
BUDGET_LINES = (
    "The office will release {m} for a single layer.",
    "Spending for one layer stops at {m}.",
    "A single acquisition can draw {m} from the note.",
    "Funds available for one layer: {m}.",
    "The note lets one layer draw {m}.",
    "One holding may consume up to {m}.",
    "Cash on the note for one layer stands near {m}.",
    "Pay no more than {m} for one layer.",
    "The desk can put {m} toward one layer.",
    "Single layer allotment reads {m}.",
)
ORDER_LINES = (
    "Keep the printed order of the holdings below.",
    "Do not sort the slips; the print order is the catalog order.",
    "Read each holding from top to bottom and leave that sequence.",
    "The register order below is the catalog order.",
    "Take the cards in the order printed.",
    "Holdings are already in catalog order.",
    "Walk the list from the first slip to the last.",
    "The packet order is the catalog order.",
    "Leave the entries in the order shown.",
    "Catalog order is the order of the slips below.",
)
LEADS = (
    "Holding follows.",
    "Next slip.",
    "Catalog card.",
    "Register row.",
    "Quote sheet.",
    "File card.",
    "Pull line.",
    "Desk copy.",
    "Shelf card.",
    "List row.",
)
CLOSINGS = (
    "End of extract.",
    "No further holdings were printed.",
    "Extract stops here.",
    "Nothing else was on the pull.",
    "End of the packet.",
    "No more slips in this print.",
    "End of the register.",
    "Packet ends here.",
    "End of the file note.",
    "Printout ends here.",
)
SENTENCE_SETS = (
    {
        "name": "The layer title is {v}.",
        "publisher": "The citation names {v}.",
        "format": "The container on the shelf is {v}.",
        "coverage": "The footprint note says {v}.",
        "year": "The vintage stamp reads {v}.",
        "access": "The release path reads {v}.",
        "price": "The charge reads {v}.",
    },
    {
        "name": "Catalogers filed this under the title {v}.",
        "publisher": "Steward on the slip is {v}.",
        "format": "Shelf media reads {v}.",
        "coverage": "Extent line says {v}.",
        "year": "Crews compiled it in {v}.",
        "access": "Obtainment line says {v}.",
        "price": "Billing line shows {v}.",
    },
    {
        "name": "This holding is titled {v}.",
        "publisher": "Credit the org {v}.",
        "format": "Stored as {v}.",
        "coverage": "Place line says {v}.",
        "year": "Flight stamp shows {v}.",
        "access": "Access line says {v}.",
        "price": "Pay line shows {v}.",
    },
)


def choose(options, n, slot):
    return options[(n // 4 + slot) % len(options)]


def money(amount):
    if amount >= 1000:
        return f"${amount:,}"
    return f"${amount}"


def slot_specs(n, min_year, budget, raw):
    over = budget + 250 + (raw[4] % 4) * 100
    high = budget + 2000 + (raw[5] % 5) * 50
    aged = n % 2 == 0
    specs = []
    specs.append(("inside_area", min_year, NONPDF[n % 4], "open_download", 0 if n % 2 == 0 else 40))
    access_out = ("open_download", "on_request", "paid", "restricted")[n % 4]
    year_out = min_year - 1 if aged else min_year + 2
    price_out = budget if access_out == "paid" else 0
    specs.append(("outside_area", year_out, NONPDF[(n + 1) % 4], access_out, price_out))
    specs.append(("inside_area", min_year - 1, NONPDF[(n + 2) % 4], "paid", over))
    year_mid = min_year - 1 if aged else min_year + 1
    kind = n % 3
    if kind == 0:
        specs.append(("inside_area", year_mid, "pdf_map", "open_download", 0))
    elif kind == 1:
        specs.append(("inside_area", year_mid, "shapefile", "restricted", over))
    else:
        specs.append(("inside_area", year_mid, "geotiff", "paid", over))
    count = COUNTS[n % 10]
    if count >= 5:
        specs.append(("inside_area", min_year + 1 + (n % 3), NONPDF[(n + 3) % 4], "paid", budget))
    if count >= 6:
        specs.append(("inside_area", min_year + 3, "csv_points", "on_request", high))
    return specs


def record_text(bits, order, labels, grammar, sentences):
    parts = []
    for key in order:
        value = bits[key]
        if grammar == 2:
            parts.append(sentences[key].format(v=value))
        else:
            parts.append(f"{labels[key]}: {value}")
    if grammar == 1:
        return "; ".join(parts)
    return "\n".join(parts)


def document(n, region, min_year, budget_text, blocks, order, labels, grammar):
    mark = MARKS[n % 12] + " " + MARKS[(n // 12) % 12]
    lines = [
        BANNERS[n % 10],
        f"Sheet mark {mark}.",
        PURPOSES[n % 10],
        REG_LINES[n % 10].format(r=region),
        YEAR_LINES[n % 10].format(y=min_year),
        BUDGET_LINES[n % 10].format(m=budget_text),
        ORDER_LINES[n % 10],
    ]
    if grammar == 1:
        legend = "; ".join(labels[key] for key in order)
        lines.append("Columns run in this order: " + legend + ".")
    lead = LEADS[n % 10]
    lines.append("\n\n".join(lead + "\n" + block for block in blocks))
    lines.append(CLOSINGS[n % 10])
    return "\n".join(lines)


def build(seed, n):
    raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    region = REGIONS[n % len(REGIONS)]
    min_year = 2014 + raw[0] % 8
    budget = BUDGETS[raw[1] % len(BUDGETS)]
    order = ORDERS[raw[2] % len(ORDERS)]
    grammar = n % 3
    labels = dict(zip(KEYS, LABEL_ROWS[n % 10]))
    sentences = SENTENCE_SETS[(n // 3) % 3]
    datasets = []
    blocks = []
    for slot, spec in enumerate(slot_specs(n, min_year, budget, raw)):
        coverage, year, fmt, access, price = spec
        extra = EXTRAS[slot]
        theme = THEMES[(n * 5 + slot) % len(THEMES)]
        if extra:
            name = f"{region} {extra} {theme}"
        else:
            name = f"{region} {theme}"
        publisher = PUBS[(n * 3 + slot) % len(PUBS)]
        datasets.append({
            "name": name,
            "publisher": publisher,
            "format": fmt,
            "coverage": coverage,
            "year": year,
            "access": access,
            "price_usd": price,
        })
        bits = {
            "name": name,
            "publisher": publisher,
            "format": choose(FORMAT_CUES[fmt], n, slot),
            "coverage": choose(COVER_CUES[coverage], n, slot),
            "year": str(year),
            "access": choose(ACCESS_CUES[access], n, slot),
            "price": money(price),
        }
        blocks.append(record_text(bits, order, labels, grammar, sentences))
    facts = {
        "project_region": region,
        "min_year": min_year,
        "budget_usd": budget,
        "datasets": datasets,
    }
    text = document(n, region, min_year, money(budget), blocks, order, labels, grammar)
    token = f"t512-{n:02d}"
    if len(token) > 40:
        token = "t512-" + hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:16]
    return {"id": "v-" + token, "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
