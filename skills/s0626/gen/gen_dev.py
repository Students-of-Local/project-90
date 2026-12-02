#!/usr/bin/env python3
import argparse
import hashlib
import json

FAMILY = "s0626"
SAMPLE_NO = 626
TASK_ID = "5744"

COURSE_TITLES = [
    "Theories of Built Form",
    "History of Modern Architecture",
    "Urban Housing Studies",
    "Sustainable Building Systems",
    "Architectural Criticism Seminar",
    "Materials and Construction",
    "Landscape and Settlement Design",
    "Digital Fabrication Theory",
]
FIRST = ["Lena", "Marco", "Ada", "Tomas", "Nadia", "Felix", "Irene", "Oskar", "Priya", "Samuel"]
LAST = ["Ortiz", "Bell", "Kovac", "Lindqvist", "Mensah", "Varga", "Okafor", "Haddad", "Reyes", "Strand"]
TITLE_A = ["Ground Plans", "Facade Systems", "Civic Spaces", "Timber Frames", "Courtyard Houses",
           "Concrete Cities", "Light and Form", "Adaptive Reuse", "Structural Imagination"]
TITLE_B = ["in Practice", "Review", "and Memory", "Revisited", "a Survey", "Across Regions"]
KINDS = ["book", "article", "monograph"]
KIND_PHRASE = {"book": "Book", "article": "Journal article", "monograph": "Monograph study"}
LEVEL_PHRASE = {
    "undergraduate": ["Undergraduate course", "upper-division course", "200-level course"],
    "graduate": ["Graduate seminar", "master's course", "graduate course"],
}


def rnd(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h, 16) % mod


def build(seed, n):
    level = "undergraduate" if rnd(seed, n, "lvl", 2) == 0 else "graduate"
    course_title = COURSE_TITLES[rnd(seed, n, "ct", len(COURSE_TITLES))]
    count = 2 + rnd(seed, n, "cnt", 4)
    sources = []
    used = set()
    for i in range(count):
        a = FIRST[rnd(seed, n, f"af{i}", len(FIRST))] + " " + LAST[rnd(seed, n, f"al{i}", len(LAST))]
        t = TITLE_A[rnd(seed, n, f"ta{i}", len(TITLE_A))] + " " + TITLE_B[rnd(seed, n, f"tb{i}", len(TITLE_B))]
        if t in used:
            t = t + f" {i + 1}"
        used.add(t)
        y = 1995 + rnd(seed, n, f"y{i}", 30)
        k = KINDS[rnd(seed, n, f"k{i}", 3)]
        sources.append({"author": a, "title": t, "year": y, "kind": k})
    return course_title, level, sources


def render(seed, n, course_title, level, sources):
    lines = []
    style = rnd(seed, n, "style", 3)
    lvl_txt = LEVEL_PHRASE[level][rnd(seed, n, "lvltxt", 3)]
    if style == 0:
        lines.append(f"Course: {course_title}. {lvl_txt}.")
    elif style == 1:
        lines.append(f"Reading list request for {course_title} ({lvl_txt}).")
    else:
        lines.append(f"{lvl_txt} titled {course_title} needs outside reading.")
    lines.append("Candidate library sources:")
    for i, s in enumerate(sources):
        yr = str(s["year"])
        if rnd(seed, n, f"comma{i}", 2) == 0 and s["year"] >= 1000:
            yr = str(s["year"])
        kind_txt = KIND_PHRASE[s["kind"]]
        if rnd(seed, n, f"order{i}", 2) == 0:
            lines.append(f"- {s['author']}, \"{s['title']}\", {yr}, {kind_txt}")
        else:
            lines.append(f"{i + 1}. {kind_txt}: {s['title']} by {s['author']} ({yr})")
    return "\n".join(lines)


def make_row(seed, n):
    course_title, level, sources = build(seed, n)
    text = render(seed, n, course_title, level, sources)
    facts = {"course": {"title": course_title, "level": level}, "sources": sources}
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
    for n in range(args.per_task):
        print(json.dumps(make_row(args.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
