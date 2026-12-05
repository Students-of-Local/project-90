import argparse
import hashlib
import json
import sys

# Dev case generator for family s0512.
# Task: locate and obtain existing geographic information databases.
# Each row is a realistic portal search export: a request header plus a set of
# listing records. Facts are stated as document fields, not as a pre-extracted list.

THEMES = ["hydrography", "land_cover", "roads", "parcels", "elevation", "soils"]
THEME_CUES = {
    "hydrography": ["hydrography", "streams and lakes", "watercourses"],
    "land_cover": ["land cover", "land use and land cover"],
    "roads": ["road centerlines", "street network", "roads"],
    "parcels": ["parcels", "cadastral"],
    "elevation": ["elevation", "DEM", "lidar terrain"],
    "soils": ["soils", "soil survey"],
}
FORMATS = ["shapefile", "geopackage", "file_geodatabase", "geotiff", "csv_points", "pdf_map"]
FORMAT_CUES = {
    "shapefile": ["shapefile"],
    "geopackage": ["GeoPackage"],
    "file_geodatabase": ["file geodatabase"],
    "geotiff": ["GeoTIFF"],
    "csv_points": ["CSV with X/Y"],
    "pdf_map": ["PDF map"],
}
ACCESSES = ["open_download", "api_service", "request_form", "paid_license", "agreement_required"]
ACCESS_CUES = {
    "open_download": ["open download", "direct download", "free download"],
    "api_service": ["web service", "REST API", "API endpoint"],
    "request_form": ["request form", "order form", "by request"],
    "paid_license": ["paid license", "fee-based", "purchase"],
    "agreement_required": ["data sharing agreement", "signed agreement", "MOU"],
}
STATUS_CUES = {"current": ["current", "active", "in service"],
               "retired": ["retired", "withdrawn", "archived"]}

AREAS = ["Marlow County", "Orrin County", "Harbor Point Township", "Vale Valley",
         "Keth Basin", "Ostrand Parish", "Lower Miren District", "Pellon Ridge"]
PARENTS = ["Tessen State", "Calder Province", "Northern Reach", "Ambrel Region"]
PUBLISHERS = ["Tessen Dept of Natural Resources", "Orrin County GIS", "Federal Mapping Bureau",
              "Calder Land Titles Office", "Harbor Point Township", "Ambrel Geological Survey",
              "Marlow County Surveyor", "Pellon Water Authority"]
THEME_NOUNS = {"hydrography": "Hydro Layers", "land_cover": "Land Cover Survey",
               "roads": "Road Centerlines", "parcels": "Parcel Fabric",
               "elevation": "Elevation Model", "soils": "Soil Survey Units"}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def build_row(seed, n, sample_no):
    area = pick(AREAS, seed, n, "area")
    parent = pick(PARENTS, seed, n, "parent")
    if parent == area:
        parent = "Tessen State"
    theme = THEMES[(h(seed, n, "theme") % len(THEMES))]
    min_year = 2010 + h(seed, n, "miny") % 12
    scale_choices = [5000, 10000, 24000, 50000, 100000]
    max_scale = pick(scale_choices, seed, n, "maxscale")

    datasets = []
    count = 4 + h(seed, n, "count") % 3
    for i in range(count):
        salt = f"ds{i}"
        d_theme = theme if h(seed, n, salt + "t") % 3 != 0 else pick(THEMES, seed, n, salt + "tt")
        d_cov = pick([area, parent, pick(AREAS, seed, n, salt + "c")], seed, n, salt + "cv")
        d_year = min_year - 3 + h(seed, n, salt + "y") % 14
        d_scale = pick(scale_choices + [2400], seed, n, salt + "s")
        d_format = pick(FORMATS, seed, n, salt + "f")
        d_access = pick(ACCESSES, seed, n, salt + "a")
        d_status = "retired" if h(seed, n, salt + "st") % 5 == 0 else "current"
        publisher = pick(PUBLISHERS, seed, n, salt + "p")
        if d_access == "request_form" or (d_access == "agreement_required" and h(seed, n, salt + "o") % 2):
            access_point = pick(["Records Desk, Orrin County Assessor",
                                 "Surveyor Office, Marlow County Annex",
                                 "Land Records Desk, Harbor Point Town Hall"], seed, n, salt + "ap")
        else:
            access_point = f"https://{publisher.split()[0].lower()}-gis-{i}.example/{theme}-{n}"
        title = f"{pick(AREAS, seed, n, salt + 'tn').split()[0]} {THEME_NOUNS[d_theme]} {d_year}"
        datasets.append({
            "title": title, "publisher": publisher, "access_point": access_point,
            "theme": d_theme, "coverage_area": d_cov, "year": d_year,
            "scale_denominator": d_scale, "format": d_format, "access": d_access,
            "status": d_status,
        })

    # Build a messy portal export: request header, then listing records.
    fmt_scale = lambda v: f"1:{v:,}" if h(seed, n, "comma") % 2 else f"1:{v}"
    lines = []
    if h(seed, n, "layout") % 3 == 0:
        lines.append(f"REQUEST: {area} mapping project. Study area: {area}. "
                     f"Within {parent}. Theme wanted: {THEME_CUES[theme][0]}. "
                     f"Reference year {min_year} or later. Coarsest acceptable scale {fmt_scale(max_scale)}.")
    elif h(seed, n, "layout") % 3 == 1:
        lines.append(f"Project brief for {area} (inside {parent}). Needed theme: {THEME_CUES[theme][-1]}. "
                     f"Data must be from {min_year} onward, no coarser than {fmt_scale(max_scale)}.")
    else:
        lines.append(f"Data request\nStudy area: {area}\nParent region: {parent}\n"
                     f"Theme: {THEME_CUES[theme][0]}\nMinimum year: {min_year}\n"
                     f"Max scale: {fmt_scale(max_scale)}")
    lines.append("Portal search results:")
    for i, d in enumerate(datasets):
        yr_part = d["title"]
        scale_txt = f"{d['scale_denominator']:,}" if h(seed, n, f"sc{i}") % 2 else str(d['scale_denominator'])
        lines.append(
            f"{i + 1}. {yr_part} | publisher: {d['publisher']} | covers {d['coverage_area']} | "
            f"year {d['year']} | scale 1:{scale_txt} | format {FORMAT_CUES[d['format']][0]} | "
            f"theme {THEME_CUES[d['theme']][0]} | access {ACCESS_CUES[d['access']][0]} | "
            f"status {STATUS_CUES[d['status']][0]} | get it at {d['access_point']}"
        )
    text = "\n".join(lines)

    facts = {
        "study_area": area,
        "parent_area": parent,
        "required_theme": theme,
        "min_year": min_year,
        "max_scale_denominator": max_scale,
        "datasets": datasets,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 512
    for n in range(args.per_task):
        row = build_row(args.seed, n, sample_no)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
