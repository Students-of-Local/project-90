import argparse
import hashlib
import json
import sys

FAMILY = "s0635"
SAMPLE_NO = 635

SUBJECTS = ["atmospheric_science", "oceanography", "geology", "space_science"]
SUBJ_CUES = {
    "atmospheric_science": ["atmospheric science", "meteorology"],
    "oceanography": ["oceanography", "marine science"],
    "geology": ["geology", "solid earth"],
    "space_science": ["space science", "planetary science"],
}
MTYPES = ["journal_article", "monograph", "technical_report", "textbook", "popular_article", "web_page"]
MT_CUES = {
    "journal_article": ["journal article", "peer-reviewed"],
    "monograph": ["monograph", "scholarly book"],
    "technical_report": ["technical report", "agency report"],
    "textbook": ["textbook", "course text"],
    "popular_article": ["magazine article", "popular article"],
    "web_page": ["web page", "website"],
}
AUTHORS = ["Okafor", "Lindqvist", "Brandt", "Van Der Berg", "Mbeki", "Hart", "Duarte",
           "Kowalski", "Nakamura", "Pacific Weather Survey", "Reyes", "Haddad"]
TITLES = ["Coastal Upwelling Dynamics", "Deep Water Formation", "Introduction to the Oceans",
          "Sea Ice Thickness Trends", "Basalt Flow Chronology", "Fault Scarp Mapping",
          "Typhoon Season Review", "Mesoscale Storm Tracking", "Lunar Regolith Survey",
          "Mantle Convection Models", "Aerosol Transport Notes", "Tidal Mixing Observations"]


def rnd(seed, n, tag):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(h[:8], "big")


def pick(seq, seed, n, tag):
    return seq[rnd(seed, n, tag) % len(seq)]


def make_row(seed, n):
    focus = pick(SUBJECTS, seed, n, "focus")
    min_year = 2000 + rnd(seed, n, "my") % 15
    page_limit = 50 + (rnd(seed, n, "pl") % 10) * 10
    weeks = 2 + rnd(seed, n, "wk") % 10
    count = 4 + rnd(seed, n, "cnt") % 4
    items = []
    for i in range(count):
        tag = f"item{i}"
        author = pick(AUTHORS, seed, n, tag + "a")
        title = pick(TITLES, seed, n, tag + "t")
        year = min_year - 3 + rnd(seed, n, tag + "y") % 15
        pages = 20 + rnd(seed, n, tag + "p") % 200
        mt = pick(MTYPES, seed, n, tag + "m")
        subj = focus if rnd(seed, n, tag + "s") % 3 else pick(SUBJECTS, seed, n, tag + "s2")
        items.append({"author": author, "title": title, "year": year, "pages": pages,
                      "material_type": mt, "subject": subj})
    facts = {"course_focus": focus, "min_year": min_year, "weekly_page_limit": page_limit,
             "semester_weeks": weeks, "items": items}
    lines = [f"Course reading list request. Course focus: {SUBJ_CUES[focus][0]}.",
             f"Accept publications from {min_year} onward. Weekly reading cap: {page_limit} pages. "
             f"Semester length: {weeks} weeks.", "Candidate library records:"]
    for it in items:
        mt_phrase = MT_CUES[it["material_type"]][0]
        sj_phrase = SUBJ_CUES[it["subject"]][0]
        lines.append(f"- {it['author']}, {it['title']} ({it['year']}), {it['pages']} pages, "
                     f"{mt_phrase}, catalogued under {sj_phrase}.")
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t773-{n:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(make_row(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
