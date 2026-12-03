import argparse
import hashlib
import json

THEMES = ["hydrology", "land_cover", "roads", "elevation", "parcels", "population"]
THEME_CUE = {
    "hydrology": ["hydrography", "streams and rivers"],
    "land_cover": ["land cover", "land use"],
    "roads": ["road centerlines", "street network"],
    "elevation": ["elevation model", "DEM"],
    "parcels": ["parcel boundaries", "cadastral"],
    "population": ["census population", "demographic counts"],
}
ACCESSES = ["open_download", "request_required", "paid_license", "unavailable"]
ACCESS_CUE = {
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

AREA_NAMES = ["Marlow County", "Tern Valley", "Briar District", "Kesh Basin", "Oxley Shire", "Vane Parish"]
STATE_NAMES = ["Orrin State", "Kesh Province", "Dunmore State", "Ilvane Province"]
COUNTRY_NAMES = ["Valdoria", "Lorvania", "Terrenne", "Asmara Republic"]
DS_WORDS = ["Streams", "Atlas", "Grid", "Survey", "Inventory", "Layer", "Register"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_year(y, style):
    return str(y)


def build(seed, n):
    sal = ""
    area = pick(AREA_NAMES, seed, n, "area")
    state = pick(STATE_NAMES, seed, n, "state")
    country = pick(COUNTRY_NAMES, seed, n, "country")
    theme = pick(THEMES, seed, n, "theme")
    min_year = 2008 + h(seed, n, "minyear") % 12
    count = 3 + h(seed, n, "count") % 3
    datasets = []
    for i in range(count):
        dt = pick(THEMES, seed, n, f"dt{i}")
        if i == 0 and h(seed, n, "first") % 2 == 0:
            dt = theme
        cov_choice = h(seed, n, f"cov{i}") % 3
        if cov_choice == 0:
            cov = area
        elif cov_choice == 1:
            cov = state
        else:
            cov = country
        year = min_year - 4 + (h(seed, n, f"yr{i}") % 14)
        acc = pick(ACCESSES, seed, n, f"acc{i}")
        word = pick(DS_WORDS, seed, n, f"w{i}")
        name = f"{area.split()[0]} {word} {year}" if i % 2 == 0 else f"{cov} {word} {year}"
        datasets.append({
            "name": name,
            "coverage_area": cov,
            "theme": dt,
            "release_year": year,
            "access": acc,
        })
    facts = {
        "study_area": area,
        "state_name": state,
        "country_name": country,
        "required_theme": theme,
        "min_year": min_year,
        "datasets": datasets,
    }
    lines = []
    lines.append(f"Project brief: study area {area}, within {state}, {country}.")
    cue = pick(THEME_CUE[theme], seed, n, "tcue")
    lines.append(f"We need {cue} data for the study area. Oldest acceptable release year: {min_year}.")
    lines.append("Catalog of candidate datasets:")
    for i, d in enumerate(datasets):
        acue = pick(ACCESS_CUE[d["access"]], seed, n, f"ac{i}")
        tcue = pick(THEME_CUE[d["theme"]], seed, n, f"tc{i}")
        lines.append(
            f"- {d['name']} | covers {d['coverage_area']} | {tcue} | released {d['release_year']} | {acue}"
        )
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t512-{n:02d}",
            "sample_no": 512,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
