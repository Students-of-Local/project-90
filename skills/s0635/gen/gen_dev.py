import argparse
import hashlib
import json

TASK_SAMPLE = 635

COURSES = [
    ("atmospheric_science", "atmospheric science"),
    ("oceanography", "oceanography"),
    ("geology", "geology"),
    ("space_science", "space science"),
]

MATERIALS = [
    ("journal_article", "journal article"),
    ("monograph", "monograph"),
    ("technical_report", "technical report"),
    ("textbook", "textbook"),
    ("popular_article", "magazine article"),
    ("web_page", "web page"),
]

AUTHORS = [
    "Okafor", "Lindqvist", "Brandt", "Van Der Berg", "Mbeki", "Hart",
    "Pacific Weather Survey", "Moreau", "Iwasaki", "Castellano", "Nakamura",
    "Delacroix", "Ferreira", "Obi", "Sorensen", "Kowalczyk",
]

TITLES = [
    "Coastal Upwelling Dynamics", "Deep Water Formation", "Sea Ice Thickness Trends",
    "Basalt Flow Chronology", "Fault Scarp Mapping", "Typhoon Season Review",
    "Stratospheric Ozone Recovery", "Mars Dust Storm Cycles", "Plate Boundary Seismicity",
    "Ocean Heat Content Budgets", "Jovian Magnetosphere Notes", "Cloud Droplet Nucleation",
    "Volcanic Ash Transport", "Tidal Mixing Processes", "Aerosol Radiative Forcing",
    "Glacial Erosion Patterns",
]


def h(seed, n, tag=""):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def build(seed, n):
    r = lambda tag, mod: h(seed, n, tag) % mod
    course_key, course_cue = COURSES[r("c", len(COURSES))]
    min_year = 2000 + r("y", 20)
    weekly_limit = 40 + 10 * r("p", 14)
    semester_weeks = 2 + r("w", 14)
    count = 4 + r("n", 4)
    items = []
    for i in range(count):
        mat_key, mat_cue = MATERIALS[r(f"m{i}", len(MATERIALS))]
        subj_key, subj_cue = COURSES[r(f"s{i}", len(COURSES))]
        author = AUTHORS[r(f"a{i}", len(AUTHORS))]
        title = TITLES[r(f"t{i}", len(TITLES))]
        year = min_year - 5 + r(f"yr{i}", 25)
        pages = 15 + r(f"pg{i}", 380)
        items.append({
            "author": author, "title": title, "year": year, "pages": pages,
            "material_type": mat_key, "subject": subj_key,
            "_mat_cue": mat_cue, "_subj_cue": subj_cue,
        })
    if r("dup", 2) == 0 and len(items) >= 2:
        items[1]["author"] = items[0]["author"]
        items[1]["title"] = items[0]["title"]
    lines = []
    lines.append(f"Course header: {course_cue} reading list")
    lines.append(f"Earliest accepted year: {min_year}")
    lines.append(f"Weekly page ceiling: {weekly_limit} pages per week")
    lines.append(f"Semester length: {semester_weeks} weeks available")
    lines.append("Candidate records:")
    for it in items:
        pages_txt = f"{it['pages']:,}" if it["pages"] >= 1000 else str(it["pages"])
        lines.append(
            f"- {it['author']}, \"{it['title']}\" ({it['year']}), {it['pages']} pages, "
            f"{it['_mat_cue']}, catalogued under {it['_subj_cue']}"
        )
    text = "\n".join(lines)
    facts_items = []
    for it in items:
        facts_items.append({
            "author": it["author"], "title": it["title"], "year": it["year"],
            "pages": it["pages"], "material_type": it["material_type"],
            "subject": it["subject"],
        })
    facts = {
        "course_focus": course_key,
        "min_year": min_year,
        "weekly_page_limit": weekly_limit,
        "semester_weeks": semester_weeks,
        "items": facts_items,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
