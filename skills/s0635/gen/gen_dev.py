import argparse
import hashlib
import json
import sys

SUBJ = {
    "atmosphere": ("atmospheric science", "atmospheric dynamics"),
    "oceans": ("physical oceanography", "ocean circulation"),
    "solid_earth": ("solid-earth geophysics", "seismology and tectonics"),
    "hydrology": ("hydrology", "surface and groundwater"),
    "paleoclimate": ("paleoclimatology", "ancient climates"),
    "planetary": ("planetary science", "space and planetary geology"),
}
STYPE = {
    "journal_article": ("journal article", "peer-reviewed article"),
    "monograph": ("monograph", "scholarly book"),
    "technical_report": ("technical report", "agency report"),
    "dataset": ("dataset", "data release"),
    "news_article": ("news article", "magazine feature"),
    "web_page": ("web page", "blog post"),
    "textbook": ("introductory textbook", "general textbook"),
}
ACCESS = {
    "open_access": ("open access", "free full text"),
    "library_licensed": ("library license", "subscription via library"),
    "not_available": ("not held", "out of print"),
}
SURN = ["Okafor", "Lindqvist", "Brandvold", "Teague", "Haddad", "Mwangi", "Vance",
        "Ibarra", "Sorensen", "Abara", "Nakamura", "Delacroix", "Ferreira", "Oyelaran",
        "Petrova", "Quinlan", "Hashemi", "Kowalczyk"]
INIT = ["L. M.", "P.", "S.", "R.", "N.", "T.", "K.", "C.", "A. J.", "E.", "Y.", "M.", "B. R.", "O.", "D.", "V.", "H.", "W."]
TOPIC = ["Jet Stream Variability", "Deep Water Formation", "Storm Track Shifts",
         "Mixed Layer Heat Budgets", "Subduction Zone Seismicity", "Monsoon Onset Records",
         "Impact Crater Scaling", "Martian Dune Fields", "Groundwater Recharge Rates",
         "Eddy Heat Transport", "Ice Core Oxygen Isotopes", "Tropical Cyclone Intensity",
         "Aquifer Drawdown Trends", "Lunar Regolith Gardening", "Ocean Carbon Uptake",
         "Tectonic Plate Kinematics"]
VENUE = ["Journal of Climate Dynamics", "Marine Press", "Ocean Agency", "Basin Data Center",
         "Tectonics Quarterly", "Icarus Letters", "Planetary Mapping Office", "Campus Science Books",
         "National Weather Agency", "Weather Notebook", "Climate Digest", "Journal of Ocean Fluids"]
UNITS = ["atmosphere", "oceans", "solid_earth", "hydrology", "paleoclimate", "planetary"]
COURSES = ["GEOS 340 Climate and Ocean Systems", "ASTR 410 Planetary Surfaces",
           "GEOL 215 Earth Processes", "ESCI 300 Water and Climate", "OCEAN 250 Marine Physics",
           "GEOS 480 Paleoclimate Seminar"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def make_case(seed, n):
    u1 = pick(UNITS, seed, n, "u1")
    u2 = pick([u for u in UNITS if u != u1], seed, n, "u2")
    earliest = 2000 + h(seed, n, "ey") % 20
    maxp = 25 + h(seed, n, "mp") % 30
    count = 5 + h(seed, n, "cnt") % 4
    items = []
    for i in range(count):
        tag = f"it{i}"
        subj = pick(UNITS, seed, n, tag + "s") if h(seed, n, tag + "x") % 3 else (u1 if i % 2 == 0 else u2)
        year = earliest - 3 + h(seed, n, tag + "y") % 18
        title = pick(TOPIC, seed, n, tag + "t")
        if items and h(seed, n, tag + "d") % 4 == 0:
            prev = items[h(seed, n, tag + "p") % len(items)]
            title = prev["title"].lower() if h(seed, n, tag + "c") % 2 else prev["title"]
            author = prev["author"]
        else:
            author = f"{pick(SURN, seed, n, tag + 'a')}, {pick(INIT, seed, n, tag + 'i')}"
        items.append({
            "author": author,
            "year": year,
            "title": title,
            "venue": pick(VENUE, seed, n, tag + "v"),
            "subject": subj,
            "source_type": pick(list(STYPE), seed, n, tag + "st"),
            "access": pick(list(ACCESS), seed, n, tag + "ac"),
            "pages": 3 + h(seed, n, tag + "pg") % 60,
        })
    facts = {
        "course_title": pick(COURSES, seed, n, "course"),
        "assignment": {"unit_1_subject": u1, "unit_2_subject": u2,
                       "earliest_year": earliest, "max_pages": maxp},
        "items": items,
    }
    return facts


def render_item(it, style, seed, n, idx):
    cue_s = pick(SUBJ[it["subject"]], seed, n, f"cs{idx}")
    cue_t = pick(STYPE[it["source_type"]], seed, n, f"ct{idx}")
    cue_a = pick(ACCESS[it["access"]], seed, n, f"ca{idx}")
    pages = f"{it['pages']:,}" if it["pages"] >= 1000 else str(it["pages"])
    if style == 0:
        return (f"{it['author']} ({it['year']}). {it['title']}. {it['venue']}. "
                f"Subject: {cue_s}. Type: {cue_t}. Access: {cue_a}. Length: {pages} pages.")
    if style == 1:
        return (f"- {it['title']} by {it['author']}, {it['year']}, {it['venue']} "
                f"({cue_t}; {cue_s}; {cue_a}; pp. {pages})")
    return (f"Entry | {it['author']} | {it['year']} | {it['title']} | {it['venue']} | "
            f"{cue_s} | {cue_t} | {cue_a} | {pages}")


def render(facts, seed, n):
    a = facts["assignment"]
    u1c = pick(SUBJ[a["unit_1_subject"]], seed, n, "u1c")
    u2c = pick(SUBJ[a["unit_2_subject"]], seed, n, "u2c")
    style = h(seed, n, "style") % 3
    head = (f"Course: {facts['course_title']}\n"
            f"Request: outside reading for two units, one on {u1c} and one on {u2c}. "
            f"Earliest acceptable year {a['earliest_year']}; a required reading may be at most "
            f"{a['max_pages']} pages (max_pages). Compile the bibliography of specialized "
            f"materials and drop duplicates, non-specialized, off-topic, too-old and unavailable sources.\n")
    lines = [render_item(it, style, seed, n, i) for i, it in enumerate(facts["items"])]
    if style == 2:
        body = "Raw export:\nAuthor | Year | Title | Venue | Subject | Type | Access | Pages\n" + "\n".join(lines)
    else:
        body = "Raw search export:\n" + "\n".join(lines)
    return head + body + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts = make_case(args.seed, n)
        text = render(facts, args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t635-{n:02d}",
            "sample_no": 635,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
