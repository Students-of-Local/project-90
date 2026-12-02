import argparse
import hashlib
import json

FAMILY = "s0626"
SAMPLE_NO = 626

TOPICS = [
    ("architectural history", "history"),
    ("building technology", "technology"),
    ("urban design", "urban"),
    ("sustainable design", "sustainable"),
    ("architectural theory", "theory"),
]

AUTHORS = [
    ("A. Ortega", "Ortega"),
    ("M. Lindqvist", "Lindqvist"),
    ("J. Achebe", "Achebe"),
    ("R. Sato", "Sato"),
    ("T. Brandt", "Brandt"),
]

TITLES = [
    ("Form and Measure", "Form and Measure"),
    ("Concrete Cities", "Concrete Cities"),
    ("The Stressed Frame", "Stressed Frame"),
    ("Light and Shelter", "Light and Shelter"),
    ("Public Space Reconsidered", "Public Space"),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    t = TOPICS[h(seed, n, "t") % len(TOPICS)]
    sources = 1 + h(seed, n, "s") % 4
    count = 2 + h(seed, n, "c") % 3
    entries = []
    for k in range(count):
        a = AUTHORS[h(seed, n, f"a{k}") % len(AUTHORS)]
        ti = TITLES[h(seed, n, f"ti{k}") % len(TITLES)]
        year = 1950 + h(seed, n, f"y{k}") % 80
        entries.append((a, ti, year))

    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Course outline. Topic: {t[0]} ({t[1]} unit).")
        lines.append(f"Outside reading required: {sources} source(s).")
        lines.append("Catalog extract:")
        for (a, ti, year) in entries:
            lines.append(f"- {a[0]}, {ti[0]}, published {year}")
    elif style == 1:
        lines.append(f"REQUEST | area={t[0]} | cue={t[1]} | sources_needed={sources}")
        for idx, (a, ti, year) in enumerate(entries, 1):
            lines.append(f"  row {idx}: {a[1]} / {ti[0]} / {year}")
    else:
        lines.append(f"Reading list worksheet for the {t[0]} course ({t[1]}).")
        lines.append(f"We need {sources} outside sources from the candidates below.")
        for (a, ti, year) in entries:
            lines.append(f"* {ti[0]} by {a[0]} ({year})")

    text = "\n".join(lines)
    facts = {
        "course_topic": t[0],
        "sources_needed": sources,
        "entries": [
            {"author": a[0], "title": ti[0], "year": year}
            for (a, ti, year) in entries
        ],
    }
    return text, facts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    args = p.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    for row in out:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
