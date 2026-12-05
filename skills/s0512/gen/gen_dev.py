import argparse
import hashlib
import json
import sys

NAMES = ["Marlow County", "Tern Valley", "Ash Creek", "Basin Ridge", "Lower Fenwick", "Pine Hollow"]
PUBS = ["County Assessor", "State Geospatial Office", "Regional Mapping Co", "Soil Survey Unit", "Water Board", "Transit Archive", "Fish and Wildlife Bureau"]
DS_NAMES = ["Parcels", "Elevation Lidar", "Wetland Inventory", "Orthophoto", "Soils Survey", "Utility Mains", "Rail Corridors", "Land Cover", "Road Centerlines", "Flood Zones"]
FORMATS = {"shapefile": "Shapefile", "geodatabase": "File geodatabase", "geotiff": "GeoTIFF", "csv_points": "CSV points", "pdf_map": "PDF map"}
COVER = {"inside_area": "Inside project area", "outside_area": "Outside project area"}
ACCESS = {"open_download": "Open download", "on_request": "Request form", "paid": "Fee required", "restricted": "Restricted"}
FORMAT_KEYS = list(FORMATS.keys())
COVER_KEYS = list(COVER.keys())
ACCESS_KEYS = list(ACCESS.keys())


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_case(seed, n):
    k = f"{seed}-{n}"
    region = pick(NAMES, k + "r")
    min_year = 2015 + h(k + "y") % 10
    budget = 500 + (h(k + "b") % 40) * 100
    count = 2 + h(k + "c") % 4
    datasets = []
    for i in range(count):
        kk = f"{k}-d{i}"
        name = f"{region} {pick(DS_NAMES, kk + 'n')}"
        pub = pick(PUBS, kk + 'p')
        fmt = pick(FORMAT_KEYS, kk + 'f')
        cov = pick(COVER_KEYS, kk + 'c')
        year = 2010 + h(kk + 'y') % 15
        acc = pick(ACCESS_KEYS, kk + 'a')
        if acc == "open_download" and h(kk + 'z') % 3 == 0:
            price = 0
        elif acc == "paid":
            price = 300 + (h(kk + 'pr') % 30) * 100
        else:
            price = 0
        if h(kk + 'eq') % 5 == 0:
            year = min_year
        if h(kk + 'bb') % 5 == 1:
            price = budget
        datasets.append({"name": name, "publisher": pub, "format": fmt, "coverage": cov,
                         "year": year, "access": acc, "price_usd": price})
    return region, min_year, budget, datasets


def fmt_price(p, k):
    if h(k) % 2 == 0 and p >= 1000:
        return f"${p:,}"
    return f"${p}"


def render(region, min_year, budget, datasets, k):
    lines = []
    style = h(k + 's') % 3
    if style == 0:
        lines.append(f"Project note: study area {region}. We need reference year {min_year} or later. Budget ceiling per dataset is {fmt_price(budget, k + 'bud')}.")
        lines.append("Catalog:")
    elif style == 1:
        lines.append(f"Requirement memo for {region}: minimum acceptable year {min_year}; per-dataset cap {fmt_price(budget, k + 'bud')}.")
        lines.append("Candidate list follows.")
    else:
        lines.append(f"Packet for {region}. Floor year {min_year}, limit {fmt_price(budget, k + 'bud')} per dataset.")
        lines.append("-- catalog excerpt --")
    for i, d in enumerate(datasets):
        fk = f"{k}-row{i}"
        price_txt = fmt_price(d["price_usd"], fk)
        line = (f"{i+1}. {d['name']} | publisher: {d['publisher']} | format: {FORMATS[d['format']]} | "
                f"{COVER[d['coverage']]} | year {d['year']} | {ACCESS[d['access']]} | listed price {price_txt}")
        lines.append(line)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        k = f"{args.seed}-{n}"
        region, min_year, budget, datasets = make_case(args.seed, n)
        text = render(region, min_year, budget, datasets, k)
        facts = {"project_region": region, "min_year": min_year, "budget_usd": budget, "datasets": datasets}
        row = {"id": f"d-s{args.seed}-t512-{n:02d}", "sample_no": 512, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
