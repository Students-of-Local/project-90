#!/usr/bin/env python3
"""Development case generator for skill s0656.

Prints JSON lines: {"id", "sample_no", "input", "facts"}.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 656
TASK_ID = "6165"

COURSES = ["EDU 540", "HIED 612", "EDU 418", "CEP 503", "EDU 701", "TCH 230"]
TOPICS = ["learning_theory", "assessment", "curriculum_design",
          "instructional_technology", "classroom_management"]
TOPIC_CUE = {
    "learning_theory": "learning theory",
    "assessment": "assessment",
    "curriculum_design": "curriculum design",
    "instructional_technology": "instructional technology",
    "classroom_management": "classroom management",
}
TYPES = ["journal_article", "book_chapter", "book", "government_report", "magazine_or_blog"]
TYPE_CUE = {
    "journal_article": "journal article",
    "book_chapter": "book chapter",
    "book": "book",
    "government_report": "government report",
    "magazine_or_blog": "blog post",
}
SURNAMES = ["Okafor", "Lindqvist", "Brightwell", "Van Der Meer", "Haddad",
            "de la Cruz", "Abara", "Nguyen", "Ferreira", "Ostrowski", "Kimura", "Mensah"]
TITLE_WORDS_A = ["Rubrics", "Feedback", "Seminar", "Motivation", "Scaffolding",
                 "Portfolios", "Quizzes", "Lectures", "Grading", "Memory"]
TITLE_WORDS_B = ["That Work", "in Practice", "Without Bias", "at Scale",
                 "A Review", "Revisited", "for Adults", "Across Courses"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_source(seed, n, j, topic_default):
    salt = f"src{j}"
    surname = pick(SURNAMES, seed, n, salt + "s")
    title = pick(TITLE_WORDS_A, seed, n, salt + "a") + " " + pick(TITLE_WORDS_B, seed, n, salt + "b")
    year = 2000 + h(seed, n, salt + "y") % 24
    stype = pick(TYPES, seed, n, salt + "t")
    topic = topic_default if h(seed, n, salt + "tp") % 3 else pick(TOPICS, seed, n, salt + "tq")
    return {"author_surname": surname, "title": title, "year": year,
            "source_type": stype, "topic_area": topic}


def build_case(seed, n):
    course = pick(COURSES, seed, n, "c")
    topic = pick(TOPICS, seed, n, "u")
    earliest = 2000 + h(seed, n, "e") % 20
    count = 4 + h(seed, n, "k") % 4
    sources = [make_source(seed, n, j, topic) for j in range(count)]
    # inject a duplicate in some rows
    if h(seed, n, "dup") % 2 == 0 and sources:
        sources.append(dict(sources[0]))
    facts = {"course_code": course, "unit_topic_area": topic,
             "earliest_year": earliest, "sources": sources}

    layout = h(seed, n, "lay") % 3
    lines = []
    if layout == 0:
        lines.append(f"Reading-list request, header {course}.")
        lines.append(f"Unit subject: {TOPIC_CUE[topic]}. Accept publications from {earliest} onward.")
        lines.append("Library search export (order as listed):")
        for s in sources:
            lines.append(
                f"| {s['author_surname']} | {s['title']} | {s['year']} | "
                f"{TYPE_CUE[s['source_type']]} | filed under {TOPIC_CUE[s['topic_area']]} |")
    elif layout == 1:
        lines.append(f"Please build the outside reading list for {course}. The unit covers {TOPIC_CUE[topic]}; "
                     f"I will not take anything published before {earliest}.")
        parts = []
        for s in sources:
            parts.append(f"{s['title']} by {s['author_surname']} ({s['year']}), a {TYPE_CUE[s['source_type']]} "
                         f"in the {TOPIC_CUE[s['topic_area']]} file")
        lines.append("Candidates came back as follows: " + "; ".join(parts) + ".")
    else:
        lines.append(f"Packet for {course}.")
        lines.append(f"Memo: unit topic is {TOPIC_CUE[topic]}, earliest year {earliest}.")
        lines.append("Export extract:")
        for s in sources:
            lines.append(f"{s['year']} :: {s['author_surname']} :: {s['title']} :: "
                         f"{TYPE_CUE[s['source_type']]} :: {TOPIC_CUE[s['topic_area']]}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
