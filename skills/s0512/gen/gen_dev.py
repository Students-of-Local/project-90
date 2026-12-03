#!/usr/bin/env python3
"""Development case generator for family s0512.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No network, no files, stdlib only. Deterministic per seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 512
TASK_ID = "5506"

THEMES = ["hydrology", "land_cover", "roads", "elevation", "parcels", "population"]
THEME_CUES = {
    "hydrology": ["hydrography", "streams and rivers"],
    "land_cover": ["land cover", "land use"],
    "roads": ["road centerlines", "street network"],
    "elevation": ["elevation model", "DEM"],
    "parcels": ["parcel boundaries", "cadastral"],
    "population": ["census population", "demographic counts"],
}
ACCESSES = ["open_download", "request_required", "paid_license", "unavailable"]
ACCESS_CUES = {
    "open_download": ["free download", "open data"],
    "request_required": ["request form", "data sharing agreement"],
    "paid_license": ["paid license", "purchase"],
    "unavailable": ["restricted", "discontinued", "not available"],
}
ACCESS_ACTION = {
    "open_download": "download",
    "request_required": "submit_request",
    "paid_license": "buy_license",
    "unavailable": "none",
}

PLACE_A = ["Marlow", "Tern", "Ashby", "Corvin", "Delmar", "Pell", "Hollis", "Brenna"]
PLACE_B = ["County", "Valley", "Basin", "District", "Reach", "Parish"]
STATE_A = ["Orrin", "Kesh", "Tavar", "Istrel", "Quenna", "Holm"]
STATE_B = ["State", "Province"]
COUNTRY = ["Valdoria", "Lorvania", "Musterland", "Carrow", "Ibenia"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_facts(seed, n):
    study = f"{pick(PLACE_A, seed, n, 'sa')} {pick(PLACE_B, seed, n, 'sb')}"
    state = f"{pick(STATE_A, seed, n, 'sta')} {pick(STATE_B, seed, n, 'stb')}"
    country = pick(COUNTRY, seed, n, 'co')
    theme = THEMES[h(seed, n, 'th') % len(THEMES)]
    min_year = 2000 + h(seed, n, 'my') % 20
    count = 3 + h(seed, n, 'cnt') % 3
    datasets = []
    areas = [study, state, country, f"{pick(PLACE_A, seed, n, 'oa')} {pick(PLACE_B, seed, n, 'ob')}"]
    for i in range(count):
        dt = THEMES[h(seed, n, f'dt{i}') % len(THEMES)] if i else theme
        area = areas[h(seed, n, f'da{i}') % len(areas)]
        year = min_year - 4 + h(seed, n, f'dy{i}') % 12
        access = ACCESSES[h(seed, n, f'dc{i}') % len(ACCESSES)]
        name = f"{area.split()[0]} {dt.replace('_', ' ').title()} {year}"
        datasets.append({
            "name": name,
            "coverage_area": area,
            "theme": dt,
            "release_year": year,
            "access": access,
        })
    return {
        "study_area": study,
        "state_name": state,
        "country_name": country,
        "required_theme": theme,
        "min_year": min_year,
        "datasets": datasets,
    }


def render(facts, seed, n):
    cue_req = THEME_CUES[facts["required_theme"]][h(seed, n, 'rq') % 2]
    lines = []
    if h(seed, n, 'lead') % 2 == 0:
        lines.append(f"Project brief: {facts['study_area']}, {facts['state_name']}, {facts['country_name']}.")
    else:
        lines.append(f"Project brief for the work in {facts['study_area']} ({facts['state_name']}, {facts['country_name']}).")
    lines.append(f"We need {cue_req} data. Oldest acceptable release year: {facts['min_year']}.")
    lines.append("Catalog of candidate datasets:")
    for i, d in enumerate(facts["datasets"]):
        tcue = THEME_CUES[d["theme"]][(h(seed, n, f'tc{i}')) % 2]
        acue = ACCESS_CUES[d["access"]][h(seed, n, f'ac{i}') % 2]
        yr = d["release_year"]
        ys = f"{yr}" if h(seed, n, f'yf{i}') % 2 else f"{yr}"
        lines.append(
            f"- {d['name']} | area: {d['coverage_area']} | theme: {tcue} | released {ys} | {acue}"
        )
    return "\n".join(lines) + "\n"


def build_row(seed, per_task, idx):
    n = idx
    facts = make_facts(seed, n)
    text = render(facts, seed, n)
    return {
        "id": f"d-s{seed}-t{TASK_ID}-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for idx in range(args.per_task):
        out.write(json.dumps(build_row(args.seed, args.per_task, idx), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
