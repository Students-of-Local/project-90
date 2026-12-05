#!/usr/bin/env python3
"""Development case generator for family s0512.

Task: locate and obtain existing geographic information databases.
Each case is a project memo plus a messy catalog pulled from several data portals.
The generator emits the source document (memo + catalog layout) and the facts;
the answer key derives decisions, obtain steps, fees and best pick.
"""
import argparse
import hashlib
import json
import sys

THEMES = ["land_cover", "hydrography", "roads", "parcels", "elevation", "soils"]
THEME_CUES = {
    "land_cover": ["land cover", "LULC", "land-use/land-cover"],
    "hydrography": ["hydrography", "streams and water bodies", "stream network"],
    "roads": ["road centerlines", "street network", "roads"],
    "parcels": ["parcel boundaries", "cadastral", "parcels"],
    "elevation": ["elevation", "DEM", "digital elevation model"],
    "soils": ["soil survey", "soil map units", "soils"],
}
FORMATS = ["shapefile", "geodatabase", "geotiff", "geojson", "pdf_map", "csv_table"]
FORMAT_CUES = {
    "shapefile": ["shapefile", ".shp"],
    "geodatabase": ["file geodatabase", ".gdb"],
    "geotiff": ["GeoTIFF", ".tif"],
    "geojson": ["GeoJSON"],
    "pdf_map": ["PDF map", "scanned PDF"],
    "csv_table": ["CSV table", "spreadsheet table"],
}
ACCESS = ["open_download", "request_form", "paid", "agreement"]
ACCESS_CUES = {
    "open_download": ["free download", "open data", "direct download"],
    "request_form": ["request form", "email request", "submit a request"],
    "paid": ["purchase", "paid license", "for sale"],
    "agreement": ["data sharing agreement", "signed agreement", "MOU required"],
}
ACCESS_TO_STEP = {
    "open_download": "download",
    "request_form": "submit_request",
    "paid": "purchase",
    "agreement": "sign_agreement",
}

AREA_NAMES = ["Harlow County", "Brindle County", "Tiller County", "Orsk Basin",
              "Vene Valley", "Kellan County", "Dorrow District", "Sable Parish"]
STATE_NAMES = ["State of Marren", "Province of Ostrel", "State of Vellan", "Province of Desh"]
COUNTRY_NAMES = ["Republic of Veldia", "Kingdom of Calda", "Union of Parse", "Commonwealth of Irrel"]
PROVIDERS = ["Marren State GIS Office", "Tiller County Survey", "Veldia Mapping Agency",
             "Harlow Lidar Consortium", "Veldia Survey Office", "Ostrel Soil Survey Unit",
             "Calda National Atlas", "Brindle Soil Cooperative", "Dorrow Hydrology Board",
             "Sable Parish Assessor", "Vellan Transport Authority", "Irrel Geodata Center"]


def rng_int(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return lo + int.from_bytes(h[:8], "big") % (hi - lo + 1)


def pick(seed, n, tag, seq):
    return seq[rng_int(seed, n, tag, 0, len(seq) - 1)]


def build_case(seed, n):
    area = pick(seed, n, "area", AREA_NAMES)
    state = pick(seed, n, "state", STATE_NAMES)
    country = pick(seed, n, "country", COUNTRY_NAMES)
    theme = pick(seed, n, "theme", THEMES)
    min_year = rng_int(seed, n, "miny", 2008, 2019)
    max_res = pick(seed, n, "res", [1, 5, 10, 15, 20, 30])
    fee_limit = pick(seed, n, "fee", [100, 150, 200, 250, 500])
    n_ds = rng_int(seed, n, "nds", 4, 6)

    datasets = []
    for i in range(n_ds):
        tag = f"ds{i}"
        ds_theme = theme if rng_int(seed, n, tag + "t", 0, 2) != 0 else pick(seed, n, tag + "tt", THEMES)
        if rng_int(seed, n, tag + "a", 0, 2) == 0:
            cov = area
        else:
            cov = pick(seed, n, tag + "c", [state, country, area])
        ds = {
            "dataset_id": f"{ds_theme[:2].upper()}-{rng_int(seed, n, tag + 'id', 100, 999)}",
            "provider": pick(seed, n, tag + "p", PROVIDERS),
            "theme": ds_theme,
            "coverage_area": cov,
            "format": pick(seed, n, tag + "f", FORMATS),
            "data_year": rng_int(seed, n, tag + "y", 2005, 2023),
            "resolution_m": pick(seed, n, tag + "r", [1, 2, 5, 10, 15, 20, 30]),
            "access": pick(seed, n, tag + "x", ACCESS),
            "fee": 0 if rng_int(seed, n, tag + "z", 0, 2) == 0 else rng_int(seed, n, tag + "fv", 40, 600),
        }
        if ds["access"] == "open_download" or ds["access"] == "request_form" or ds["access"] == "agreement":
            if rng_int(seed, n, tag + "zz", 0, 1) == 0:
                ds["fee"] = 0
        datasets.append(ds)

    facts = {
        "project_area": area,
        "project_state": state,
        "project_country": country,
        "required_theme": theme,
        "min_year": min_year,
        "max_resolution_m": max_res,
        "fee_limit": fee_limit,
        "datasets": datasets,
    }
    return facts


def render_memo(f, style):
    memo = (
        f"Project memo: we need an existing geographic database covering {f['project_area']}, "
        f"{f['project_state']}, {f['project_country']}. Required theme: "
        f"{THEME_CUES[f['required_theme']][0]}. Data must have been last updated in {f['min_year']} or later, "
        f"at resolution no coarser than {f['max_resolution_m']} m, and cost no more than "
        f"{f['fee_limit']} dollars per dataset."
    )
    if style == 1:
        memo = "MEMO. " + memo
    return memo


def render_catalog(f, style):
    lines = []
    for i, d in enumerate(f["datasets"]):
        fmt = FORMAT_CUES[d["format"]][i % len(FORMAT_CUES[d["format"]])]
        acc = ACCESS_CUES[d["access"]][i % len(ACCESS_CUES[d["access"]])]
        th = THEME_CUES[d["theme"]][i % len(THEME_CUES[d["theme"]])]
        fee_txt = f"{d['fee']:,}" if d["fee"] >= 1000 else str(d["fee"])
        if style == 0:
            lines.append(
                f"{i + 1}. Dataset {d['dataset_id']} | provider {d['provider']} | theme: {th} | "
                f"covers {d['coverage_area']} | format {fmt} | updated {d['data_year']} | "
                f"resolution {d['resolution_m']} m | access {acc} | fee ${fee_txt}"
            )
        elif style == 1:
            lines.append(
                f"Entry {i + 1}: {d['dataset_id']}, from {d['provider']}. It is a {th} layer for "
                f"{d['coverage_area']}, delivered as {fmt}. Last updated {d['data_year']}, resolution "
                f"{d['resolution_m']} meters. Access: {acc}. Fee: {fee_txt} dollars."
            )
        else:
            lines.append(
                f"- [{d['provider']}] {d['dataset_id']} / {th} / {d['coverage_area']} / {fmt} / "
                f"yr {d['data_year']} / {d['resolution_m']}m / {acc} / fee {fee_txt}"
            )
    return "\n".join(lines)


def make_input(f, seed, n):
    style = rng_int(seed, n, "style", 0, 2)
    memo_style = rng_int(seed, n, "mstyle", 0, 1)
    return (
        render_memo(f, memo_style)
        + "\n\nPortal catalog results (in listed order):\n"
        + render_catalog(f, style)
        + "\n\nFind the datasets that fit this project, state how to obtain each one, and report the total fee of the selected datasets and the best pick by finest resolution."
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        f = build_case(seed, n)
        row = {
            "id": f"d-s{seed}-t512-{n:02d}",
            "sample_no": 512,
            "input": make_input(f, seed, n),
            "facts": f,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
