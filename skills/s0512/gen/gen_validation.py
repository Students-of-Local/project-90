import argparse
import hashlib
import json

SAMPLE_NO = 512

THEME_CUES = {
    "land_cover": ["land cover", "LULC", "land-use/land-cover"],
    "hydrography": ["hydrography", "streams and water bodies", "stream network"],
    "roads": ["road centerlines", "street network", "roads"],
    "parcels": ["parcel boundaries", "cadastral", "parcels"],
    "elevation": ["elevation", "DEM", "digital elevation model"],
    "soils": ["soil survey", "soil map units", "soils"],
}
FORMAT_CUES = {
    "shapefile": ["shapefile", ".shp"],
    "geodatabase": ["file geodatabase", ".gdb"],
    "geotiff": ["GeoTIFF", ".tif"],
    "geojson": ["GeoJSON"],
    "pdf_map": ["PDF map", "scanned PDF"],
    "csv_table": ["CSV table", "spreadsheet table"],
}
ACCESS_CUES = {
    "open_download": ["free download", "open data", "direct download"],
    "request_form": ["request form", "email request", "submit a request"],
    "paid": ["purchase", "paid license", "for sale"],
    "agreement": ["data sharing agreement", "signed agreement", "MOU required"],
}

AREAS = [
    "Pellam", "Sable", "Quorin", "Hest", "Brant", "Olney", "Vesper", "Calder",
    "Mirefield", "Dunlow", "Kerrow", "Ashfen", "Tarris", "Wolden", "Fenwick",
    "Ravel", "Corbin", "Ivesham", "Nareth", "Solven", "Bramley", "Hollis",
    "Pender", "Yarrow", "Ostler", "Quinby", "Redlan", "Selby", "Towne", "Ulmer",
]
STATES = [
    "Dorrin", "Velane", "Halden", "Sorra", "Thess", "Quinnel", "Marrow", "Cinder",
    "Ostmark", "Pellin", "Arvend", "Borse", "Calthew", "Dorvan", "Eldwick",
]
COUNTRIES = [
    "Anwick", "Belora", "Corvant", "Dessel", "Elmare", "Fendris", "Gossmere",
    "Harrowick", "Iskane", "Jorlan", "Kelwick", "Lomara",
]
KINDS = [
    "Survey Unit", "Mapping Office", "Atlas Service", "Cartographic Bureau",
    "Records Office", "Spatial Cooperative", "Imagery Desk", "Archive Desk",
    "Boundary Desk", "GIS Office",
]
PREFIXES = ["BN", "QX", "HV", "LM", "CR", "WD"]
STATE_FR = ["State of {}", "Province of {}", "Commonwealth of {}"]
COUNTRY_FR = ["Republic of {}", "Kingdom of {}", "Federation of {}", "Union of {}"]
ROW_THEME = [
    "land_cover", "hydrography", "roads", "parcels", "elevation",
    "soils", "land_cover", "hydrography", "roads", "parcels",
]
LIMITS = [
    (10, 200), (15, 150), (20, 1500), (5, 100), (30, 400),
    (30, 75), (12.5, 250.5), (10, 200), (15, 60), (20, 0),
]
# Coverage key, theme, format, year offset, resolution, access, fee.
PLANS = [
    [
        ("area", "REQ", "geotiff", 0, 10, "open_download", 0),
        ("state", "REQ", "shapefile", 2, 5, "request_form", 0),
        ("country", "REQ", "geodatabase", -3, 30, "open_download", 0),
        ("area", "hydrography", "geojson", 1, 5, "paid", 75),
        ("neighbor", "REQ", "pdf_map", 4, 2, "agreement", 0),
    ],
    [
        ("state", "REQ", "geodatabase", 2, 30, "open_download", 0),
        ("area", "REQ", "shapefile", 1, 5, "paid", 150),
        ("neighbor", "REQ", "geojson", 3, 10, "agreement", 0),
        ("area", "roads", "geotiff", 2, 5, "request_form", 0),
        ("country", "REQ", "shapefile", -2, 5, "paid", 90),
    ],
    [
        ("country", "REQ", "geojson", -4, 10, "request_form", 0),
        ("neighbor", "REQ", "shapefile", 1, 5, "paid", 80),
        ("area", "REQ", "geodatabase", 2, 5, "paid", 300.5),
        ("state", "REQ", "shapefile", 0, 20, "open_download", 0),
        ("area", "soils", "csv_table", 1, 10, "paid", 40),
    ],
    [
        ("area", "REQ", "geodatabase", 3, 1, "paid", 450),
        ("neighbor", "REQ", "geojson", 2, 2, "request_form", 0),
        ("state", "REQ", "shapefile", 1, 5, "open_download", 0),
        ("country", "REQ", "pdf_map", -5, 30, "agreement", 0),
        ("area", "elevation", "geotiff", 4, 1, "paid", 40),
    ],
    [
        ("area", "REQ", "geojson", -2, 10, "request_form", 0),
        ("state", "REQ", "shapefile", 1, 50, "agreement", 25),
        ("neighbor", "REQ", "geodatabase", 2, 5, "paid", 400),
        ("country", "REQ", "geotiff", 3, 30, "open_download", 0),
        ("area", "land_cover", "pdf_map", 5, 10, "open_download", 0),
    ],
    [
        ("area", "REQ", "csv_table", 4, 10, "paid", 60),
        ("country", "REQ", "geojson", 2, 50, "agreement", 0),
        ("state", "REQ", "geodatabase", 0, 15, "open_download", 0),
        ("area", "REQ", "shapefile", 1, 10, "request_form", 0),
        ("area", "roads", "geotiff", 3, 5, "paid", 75),
        ("neighbor", "REQ", "pdf_map", -1, 20, "agreement", 0),
    ],
    [
        ("state", "REQ", "geodatabase", 1, 12.5, "open_download", 0),
        ("country", "REQ", "shapefile", 4, 30, "agreement", 0),
        ("neighbor", "REQ", "geojson", -3, 5, "request_form", 0),
        ("area", "REQ", "geotiff", 2, 2.5, "paid", 100.5),
        ("area", "hydrography", "csv_table", 2, 2.5, "paid", 250.5),
    ],
    [
        ("area", "REQ", "pdf_map", 2, 5, "agreement", 0),
        ("neighbor", "parcels", "geojson", 2, 2, "request_form", 0),
        ("state", "REQ", "shapefile", 3, 10, "paid", 200),
        ("area", "REQ", "geodatabase", 1, 5, "open_download", 0),
        ("country", "REQ", "geotiff", -4, 5, "open_download", 0),
    ],
    [
        ("area", "REQ", "csv_table", 5, 5, "open_download", 0),
        ("state", "REQ", "shapefile", -4, 5, "paid", 40),
        ("country", "REQ", "geotiff", 1, 30, "agreement", 0),
        ("neighbor", "REQ", "geojson", 3, 10, "paid", 55),
        ("area", "REQ", "geojson", 2, 5, "request_form", 0),
        ("area", "parcels", "pdf_map", 1, 5, "agreement", 0),
    ],
    [
        ("area", "elevation", "geotiff", 2, 1, "paid", 25),
        ("country", "REQ", "geotiff", -6, 10, "request_form", 0),
        ("neighbor", "REQ", "shapefile", 4, 5, "open_download", 0),
        ("area", "REQ", "geodatabase", 2, 5, "paid", 120),
        ("state", "REQ", "geojson", 0, 20, "agreement", 0),
        ("area", "REQ", "shapefile", 1, 10, "open_download", 0),
    ],
]
TITLES = [
    "MEMORANDUM FOR THE GEOGRAPHIC DATA DESK",
    "WORK ORDER -- CLEARINGHOUSE SEARCH",
    "Message from the regional mapping lead",
    "Kickoff notes for the data hunt",
    "Attachment B, quotation schedule",
    "Accession log, map library",
    "Clearinghouse metadata extract",
    "Briefing slip for the field office",
    "Interagency tasking sheet",
    "Consultant packet, holdings annex",
]
CONTEXTS = [
    "The planning board asked the geographic desk to pull an on-the-shelf database rather than digitize new plates.",
    "Accounts will not fund a new collection. Use a database the office can receive this month.",
    "Regional mapping asked for a file already published by an agency or a vendor.",
    "Do not schedule a fresh field collection. The timeline allows only a database we can get from current holders.",
    "Procurement collected quotes for databases that already exist. Reject anything that must be flown or drawn from scratch.",
    "The map library keeps cards for databases other offices already maintain.",
    "The extract was printed so a geographer can pick a database and start the transfer.",
    "The field office has no time to build layers. Bring back a database from the list.",
    "The partner agency will accept a database we get from an existing holder.",
    "The annex lists databases already in circulation. Choose one the project can take in.",
]
ASKS = [
    "Locate existing geographic information databases for the study and obtain a copy that meets the limits below.",
    "Locate databases in these existing holdings and obtain the ones the project can receive.",
    "Locate existing geographic information databases in the list and note the path to obtain them.",
    "We must locate existing databases and obtain them without starting a new collection.",
    "Locate existing databases among the quotes below and obtain only those that meet the acceptance lines.",
    "These cards describe existing geographic databases. Locate a fit and obtain it for the study.",
    "This extract lists existing databases. Locate a usable one and obtain it under the project rules.",
    "Staff need to locate existing geographic databases and obtain the files.",
    "Tasking: locate existing geographic information databases and obtain them for the partner agency.",
    "Please locate existing databases in the annex and obtain them within the fee rule.",
]
SOURCES = [
    "The holdings below were copied from agency metadata sheets.",
    "The register was exported from the clearinghouse, then pasted here.",
    "The catalog lines came from the regional data desk.",
    "Notes from the kickoff list each holding the desk already has on file.",
    "Vendor quotes were transcribed from the procurement folder.",
    "Each card was typed from the map library drawer.",
    "Each block was copied from a clearinghouse metadata printout.",
    "The slip inventory was taken from the field office binder.",
    "The lines were copied from the partner agency inventory.",
    "The annex was copied from publisher catalog sheets.",
]
LABELS = [
    "Holdings reviewed:",
    "Register:",
    "Pasted catalog:",
    "Holdings discussed:",
    "Quotes received:",
    "Cards on file:",
    "Metadata blocks:",
    "Slip inventory:",
    "Inventory lines:",
    "Annex offers:",
]
DS_TEMPLATES = [
    "Holding {dataset_id} from {provider} covers {coverage_area}. Theme listed as {theme}. File offered as {format}. Last updated {data_year}. Resolution {res} m. Access noted as {access}. Fee {fee}.",
    "{provider}; catalog {dataset_id}; area {coverage_area}; subject {theme}; medium {format}; vintage {data_year}; spacing {res} m; route {access}; charge {fee}.",
    "{dataset_id} | {provider} | {coverage_area} | {theme} | {format} | {data_year} | {res} m | {access} | {fee}",
    "The {provider} entry {dataset_id} is {theme} for {coverage_area}, issued {data_year}, at {res} m, in {format}, via {access}, priced {fee}.",
    "Quote {dataset_id}: {fee}, {access}, from {provider}. Product {theme} covering {coverage_area}. {format}, {data_year}, {res} m.",
    "Card {dataset_id}. Agency {provider}. Extent {coverage_area}. Topic {theme}. Carrier {format}. Revised {data_year}. Grain {res} m. Release {access}. Cost {fee}.",
    "{provider} posts {fee}. Medium {format}. Revised {data_year}. Subject {theme}. Extent {coverage_area}. Grain {res} m. Route {access}. Catalog {dataset_id}.",
    "Under {dataset_id}, {coverage_area} is held by {provider} ({data_year}) as {theme} at {res} m using {format}; {access}; {fee}.",
    "Item {dataset_id} -- {theme} -- {provider} -- covers {coverage_area} -- {format} -- updated {data_year} -- {res} m -- {access} -- {fee}.",
    "Annex offer {dataset_id} supplies {theme} for {coverage_area} through {provider}. They issued {format} in {data_year} at {res} m, with {access}, at {fee}.",
]
REQ_TEMPLATES = [
    "The study geography is {area}, in {state}, {country}. The project calls for {theme}. Accept a last update of {year} or later, a resolution no coarser than {res} m, and a price at or below {fee}.",
    "This job calls for {theme}, with a price cap of {fee}, a last update in {year} or later, and resolution no coarser than {res} m. The geography is {area}; {state}; {country}.",
    "The earliest last-update year is {year}. Geography runs through {area} in {state}, {country}. Resolution may not be coarser than {res} m. The theme we need is {theme}, and the fee cap is {fee}.",
    "Spend no more than {fee}. The coarsest usable resolution is {res} m. Bring back {theme}. Updates from {year} forward are acceptable. The country is {country}, within {state}, focused on {area}.",
    "Acceptance for this buy: geography {area}, {state}, {country}, with {theme}, a last update of {year} or newer, coarsest resolution {res} m, and a highest fee of {fee}.",
    "The theme wanted is {theme} for {area}. The budget is {fee}. Records from year {year} onward qualify. The place sits inside {state}. The grain limit is {res} m. The country setting is {country}.",
    "Keep resolution to {res} m or finer, use a year of {year} or later, and stay under a fee ceiling of {fee}. The theme required is {theme} for area {area}, {state}, {country}.",
    "Work is in {country}, {state}, {area}. The budget is {fee} for {theme}, at {res} m or finer, dated {year} or later.",
    "Use a year minimum of {year}, a fee maximum of {fee}, and a resolution maximum of {res} m. The country is {country}. The theme is {theme}. The jurisdiction is {state}. The study area is {area}.",
    "The theme is {theme} for {country}, study area {area}, {state}. The fee rule is {fee}. The starting year is {year}. The resolution cap is {res} m.",
]
MONEY = ["word", "sign", "word", "sign", "word", "sign", "word", "sign", "word", "sign"]


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0
        self.buf = b""

    def _pull(self, k):
        while len(self.buf) < k:
            digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
            self.n += 1
            self.buf += digest
        chunk = self.buf[:k]
        self.buf = self.buf[k:]
        return chunk

    def draw_int(self, lo, hi):
        span = hi - lo + 1
        val = int.from_bytes(self._pull(4), "big")
        return lo + (val % span)


def take(bag, pool, used):
    start = bag.draw_int(0, len(pool) - 1)
    for step in range(len(pool)):
        item = pool[(start + step) % len(pool)]
        if item not in used:
            used.add(item)
            return item
    raise RuntimeError("name pool exhausted")


def clean(n):
    if type(n) is float and n.is_integer():
        return int(n)
    return n


def num(n):
    if type(n) is int:
        return str(n)
    if n.is_integer():
        return str(int(n))
    return f"{n:.1f}"


def money_phrase(n, style):
    if type(n) is float and not n.is_integer():
        return f"{num(n)} dollars"
    if style == "sign":
        return f"${num(n)}"
    return f"{num(n)} dollars"


def cue_for(table, value, idx):
    options = table[value]
    return options[idx % len(options)]


def build_row(row, bag):
    scenario = row % 10
    used_areas = set()
    area_stem = take(bag, AREAS, used_areas)
    neigh_stem = take(bag, AREAS, used_areas)
    state_stem = take(bag, STATES, set())
    country_stem = take(bag, COUNTRIES, set())
    area = f"{area_stem} County"
    neighbor = f"{neigh_stem} County"
    state = STATE_FR[scenario % 3].format(state_stem)
    country = COUNTRY_FR[scenario % 4].format(country_stem)
    theme = ROW_THEME[scenario]
    max_res = clean(LIMITS[scenario][0])
    fee_limit = clean(LIMITS[scenario][1])
    min_year = 2012 + bag.draw_int(0, 6)
    places = {
        "area": area,
        "state": state,
        "country": country,
        "neighbor": neighbor,
    }
    stems = {
        "area": area_stem,
        "state": state_stem,
        "country": country_stem,
        "neighbor": neigh_stem,
    }
    style = MONEY[scenario]
    fee_phrase = money_phrase(fee_limit, style)
    theme_cue = cue_for(THEME_CUES, theme, scenario + 2)
    datasets = []
    lines = []
    used_providers = set()
    for cov, raw_theme, fmt, yoff, res, access, fee in PLANS[scenario]:
        slot = len(datasets)
        ds_theme = theme if raw_theme == "REQ" else raw_theme
        year = min_year + yoff
        res_n = clean(res)
        fee_n = clean(fee)
        dataset_id = f"{PREFIXES[slot]}-{100 + bag.draw_int(0, 799)}"
        kind_i = bag.draw_int(0, len(KINDS) - 1)
        provider = None
        for shift in range(len(KINDS)):
            cand = f"{stems[cov]} {KINDS[(kind_i + slot + shift) % len(KINDS)]}"
            if cand not in used_providers:
                provider = cand
                used_providers.add(cand)
                break
        datasets.append({
            "dataset_id": dataset_id,
            "provider": provider,
            "theme": ds_theme,
            "coverage_area": places[cov],
            "format": fmt,
            "data_year": year,
            "resolution_m": res_n,
            "access": access,
            "fee": fee_n,
        })
        lines.append(DS_TEMPLATES[scenario].format(
            dataset_id=dataset_id,
            provider=provider,
            coverage_area=places[cov],
            theme=cue_for(THEME_CUES, ds_theme, scenario + slot),
            format=cue_for(FORMAT_CUES, fmt, scenario + slot + 1),
            data_year=year,
            res=num(res_n),
            access=cue_for(ACCESS_CUES, access, slot + 2 * scenario),
            fee=money_phrase(fee_n, style),
        ))
    req = REQ_TEMPLATES[scenario].format(
        area=area,
        state=state,
        country=country,
        theme=theme_cue,
        year=min_year,
        res=num(max_res),
        fee=fee_phrase,
    )
    mark = chr(ord("A") + scenario)
    head = (
        f"{TITLES[scenario]}\n"
        f"Packet mark {mark}.\n"
        f"{CONTEXTS[scenario]}\n"
        f"{ASKS[scenario]}\n"
        f"{SOURCES[scenario]}"
    )
    body = "\n".join(lines)
    section = LABELS[scenario]
    if scenario in (4, 5, 6):
        text = f"{head}\n{section}\n{body}\n{req}\n"
    else:
        text = f"{head}\n{req}\n{section}\n{body}\n"
    return {
        "id": f"v-512-{row:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "project_area": area,
            "project_state": state,
            "project_country": country,
            "required_theme": theme,
            "min_year": min_year,
            "max_resolution_m": max_res,
            "fee_limit": fee_limit,
            "datasets": datasets,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args()
    bag = Bag(args.seed)
    for row in range(args.per_task):
        print(json.dumps(build_row(row, bag), ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
