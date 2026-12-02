#!/usr/bin/env python3
"""Development case generator for family s0512.

Prints JSON lines: {"id", "sample_no", "input", "facts"}.
No network, no files, stdlib only, deterministic per seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [512]

DB_NAMES = [
    "Riverbend Terrain Grid",
    "Coastal Land Cover Archive",
    "Highland Hydrology Set",
    "Prairie Soil Atlas",
    "Urban Parcel Registry",
    "Basin Elevation Mosaic",
    "Lakeshore Vegetation Survey",
    "Northern Road Network Extract",
]

STUDY_AREAS = ["Ardenvale", "Calder Basin", "Tessock Valley", "Morrow County", "Lisle Peninsula"]

ACCESS_PHRASES = {
    "direct_download": ["available by direct download", "download"],
    "api_request": ["available through an api request", "api request"],
    "license_application": ["requires a license application", "license application"],
    "not_available": ["not available for public release", "not available"],
}

ACCESS_VALUES = list(ACCESS_PHRASES.keys())


def h(seed, n, salt=""):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()


def pick(seq, digest, offset=0):
    return seq[(digest[offset % len(digest)] + 256 * (offset // len(digest))) % len(seq)]


def num(digest, offset, lo, hi):
    v = int.from_bytes(digest[offset:offset + 4], "big")
    return lo + v % (hi - lo + 1)


def build_case(seed, sample_no, n):
    d = h(seed, n)
    d2 = h(seed, n, "b")
    access = ACCESS_VALUES[(d[0] + n + seed) % len(ACCESS_VALUES)]
    phrase = ACCESS_PHRASES[access][(d[1] + n) % len(ACCESS_PHRASES[access])]
    dbname = pick(DB_NAMES, d, 2)
    area_name = pick(STUDY_AREAS, d, 3)
    study_area = num(d2, 0, 300, 9000)
    coverage = num(d2, 4, 4000, 60000)
    resolution = round(num(d2, 8, 5, 900) / 10.0, 1)
    if resolution == int(resolution):
        res_str = f"{int(resolution)}"
    else:
        res_str = f"{resolution}"
    other_name = DB_NAMES[(DB_NAMES.index(dbname) + 3) % len(DB_NAMES)]
    other_cov = num(d2, 12, 1000, 40000)
    other_res = num(d2, 16, 10, 500)
    other_access = ACCESS_VALUES[(d[5] + n + 1) % len(ACCESS_VALUES)]
    other_phrase = ACCESS_PHRASES[other_access][0]
    style = (d[6] + n) % 3

    if style == 0:
        text = (
            f"Study request for {area_name}: the study region covers {study_area:,} square kilometres.\n"
            f"Candidate catalogue entries:\n"
            f"- {dbname}: coverage {coverage:,} km2, native resolution {res_str} m, {phrase}.\n"
            f"- {other_name}: coverage {other_cov:,} km2, native resolution {other_res} m, "
            f"{other_phrase} on request.\n"
            f"Select the database that covers the study area and state how to obtain it."
        )
    elif style == 1:
        text = (
            f"DATA SHEET // {area_name} GIS procurement\n"
            f"study area (km2): {study_area}\n"
            f"| candidate | coverage km2 | resolution m | access |\n"
            f"| {dbname} | {coverage} | {res_str} | {phrase} |\n"
            f"| {other_name} | {other_cov} | {other_res} | {other_phrase} |\n"
            f"Pick one candidate for the study and record its access route."
        )
    else:
        text = (
            f"Memo: The {area_name} geographic study spans {study_area} sq km. "
            f"We reviewed {dbname}, which holds {coverage} square kilometres at {res_str} metres resolution; "
            f"access is {phrase}. The alternative, {other_name}, holds {other_cov} square kilometres at "
            f"{other_res} metres and is {other_phrase} on request. Recommend one database and its access method."
        )

    facts = {
        "study_area_km2": study_area,
        "selected_database": dbname,
        "coverage_km2": coverage,
        "resolution_m": float(resolution),
        "access_method": access,
    }
    return {
        "id": f"d-s{seed}-t512-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for sample_no in SAMPLE_NOS:
        for n in range(args.per_task):
            row = build_case(args.seed, sample_no, n)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
