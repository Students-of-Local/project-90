#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0648"
TOPICS = ["federalism", "electoral_systems", "civil_society", "international_security"]
TOPIC_CUE = {
    "federalism": "federalism",
    "electoral_systems": "electoral systems",
    "civil_society": "civil society",
    "international_security": "international security",
}
SOURCE_TYPES = ["book", "journal_article", "working_paper", "government_report", "textbook", "news_article", "blog_post"]
TYPE_CUE = {
    "book": "monograph",
    "journal_article": "journal article",
    "working_paper": "working paper",
    "government_report": "government report",
    "textbook": "textbook",
    "news_article": "newspaper article",
    "blog_post": "blog post",
}
SURNAMES = ["Okafor", "Lindqvist", "Brandt", "Tran", "Abara", "Nyquist", "Soto", "Baxter", "Haller", "Mendes", "Quist", "Ivanova"]
TITLE_WORDS = ["Federal", "Votes", "Civic", "Power", "Trust", "States", "Parties", "Security", "Borders", "Unions", "Rules", "Networks"]
COURSE_DEPTS = ["POLS", "GOVT", "PSCI"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seed, n, salt, options):
    return options[h(seed, n, salt) % len(options)]


def num(seed, n, salt, lo, hi):
    return lo + h(seed, n, salt) % (hi - lo + 1)


def fmt_num(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, n):
    topic = pick(seed, n, "topic", TOPICS)
    dept = pick(seed, n, "dept", COURSE_DEPTS)
    code_num = num(seed, n, "cnum", 100, 499)
    course_code = f"{dept} {code_num}"
    min_year = num(seed, n, "miny", 2000, 2015)
    max_pages = pick(seed, n, "maxp", [250, 300, 350, 400, 500])
    nrec = num(seed, n, "nrec", 4, 7)
    records = []
    for i in range(nrec):
        salt = f"r{i}"
        if i > 0 and h(seed, n, salt + "dup") % 6 == 0 and records:
            prev = dict(records[-1])
            prev["year"] = prev["year"] + 1
            records.append(prev)
            continue
        title = f"{pick(seed, n, salt + 't1', TITLE_WORDS)} and {pick(seed, n, salt + 't2', TITLE_WORDS)}"
        if h(seed, n, salt + "tt") % 3 == 0:
            title = title.lower()
        records.append({
            "title": title,
            "author_surname": pick(seed, n, salt + "a", SURNAMES),
            "year": num(seed, n, salt + "y", min_year - 6, 2023),
            "pages": num(seed, n, salt + "p", 6, 560),
            "source_type": pick(seed, n, salt + "s", SOURCE_TYPES),
            "subject": pick(seed, n, salt + "j", TOPICS),
            "peer_reviewed": pick(seed, n, salt + "pr", ["yes", "no"]),
        })
    comma = h(seed, n, "comma") % 2 == 0
    lines = []
    lines.append(f"Course memo: {course_code}. Unit topic: {TOPIC_CUE[topic]}. "
                 f"Accept sources from {min_year} onward, at most {fmt_num(max_pages, comma)} pages per item.")
    lines.append("Catalog export of candidate sources:")
    for idx, r in enumerate(records, 1):
        lines.append(
            f"{idx}. {r['title']} / {r['author_surname']} / {r['year']} / "
            f"{fmt_num(r['pages'], comma)} pp / {TYPE_CUE[r['source_type']]} / "
            f"subject: {TOPIC_CUE[r['subject']]} / refereed: {r['peer_reviewed']}"
        )
    text = "\n".join(lines)
    facts = {
        "course_code": course_code,
        "unit_topic": topic,
        "min_year": min_year,
        "max_pages": max_pages,
        "records": records,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    seen = set()
    for sample_no in [648]:
        for n in range(args.per_task):
            text, facts = build(args.seed, n)
            key = " ".join(text.lower().split())
            if key in seen:
                continue
            seen.add(key)
            row = {
                "id": f"d-s{args.seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            }
            out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
