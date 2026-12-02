import argparse
import hashlib
import json

COURSES = [
    "Urban Transit Planning 410",
    "Introduction to Developmental Psychology",
    "Comparative Public Health 300",
    "Modern Labor History",
    "Advanced Qualitative Methods",
    "Environmental Policy Seminar",
]
TOPICS = ["theory", "research_methods", "case_study", "history", "policy"]
TOPIC_CUE = {
    "theory": "theory",
    "research_methods": "research methods",
    "case_study": "case study",
    "history": "history",
    "policy": "policy",
}
FORMATS = ["journal_article", "monograph", "conference_paper", "textbook", "website"]
FORMAT_CUE = {
    "journal_article": "journal article",
    "monograph": "monograph",
    "conference_paper": "conference paper",
    "textbook": "textbook",
    "website": "website",
}
SURNAMES = ["Okafor", "Lindqvist", "Brandt", "Mwangi", "Abbott", "Chen", "de Vries", "Nakamura", "Adeyemi", "Holm", "Ruiz", "Kowalski"]
TITLE_WORDS = ["Fare Policy", "Transit Governance", "Sampling Small Cohorts", "Case Notes", "Funding Formulas", "Design Review", "Observation Coding", "Longitudinal Designs", "Historical Archive", "Theoretical Frame"]


def rnd(seed, n, salt, mod):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(h, 16) % mod


def build(seed, n):
    course = COURSES[rnd(seed, n, "course", len(COURSES))]
    topic = TOPICS[rnd(seed, n, "topic", len(TOPICS))]
    min_year = 2000 + rnd(seed, n, "miny", 20)
    max_pages = 20 + rnd(seed, n, "maxp", 40)
    count = 4 + rnd(seed, n, "count", 5)
    entries = []
    for i in range(count):
        ent_id = f"R{seed}{n}-{i+1}"
        surname = SURNAMES[rnd(seed, n, f"sur{i}", len(SURNAMES))]
        title = TITLE_WORDS[rnd(seed, n, f"title{i}", len(TITLE_WORDS))]
        year = min_year - 3 + rnd(seed, n, f"year{i}", 15)
        fmt = FORMATS[rnd(seed, n, f"fmt{i}", len(FORMATS))]
        subj = TOPICS[rnd(seed, n, f"subj{i}", len(TOPICS))]
        pages = 5 + rnd(seed, n, f"pages{i}", 60)
        entries.append({
            "id": ent_id,
            "author_surname": surname,
            "title": title,
            "year": year,
            "format": fmt,
            "subject": subj,
            "pages": pages,
        })
    facts = {
        "course": course,
        "topic": topic,
        "min_year": min_year,
        "max_pages": max_pages,
        "entries": entries,
    }
    lines = []
    lines.append(f"Reading assignment memo for {course}.")
    lines.append(f"Focus area: {TOPIC_CUE[topic]}. Earliest acceptable year: {min_year}. Maximum pages per item: {max_pages}.")
    lines.append("Catalog export of candidate sources:")
    for e in entries:
        lines.append(
            f"{e['id']} | {e['author_surname']} | {e['title']} | {e['year']} | "
            f"{FORMAT_CUE[e['format']]} | subject {TOPIC_CUE[e['subject']]} | {e['pages']} pages"
        )
    text = "\n".join(lines)
    return {
        "id": f"d-s{seed}-t656-{n:02d}",
        "sample_no": 656,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
