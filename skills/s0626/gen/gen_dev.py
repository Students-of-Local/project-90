import argparse
import hashlib
import json
import sys

FAMILY = "s0626"
SAMPLE_NO = 626

TITLES = [
    "History of Modern Housing",
    "Structure and Form in Public Buildings",
    "Urban Morphology Seminar",
    "Materials in Contemporary Design",
    "Theory of Architectural Space",
    "Sustainable Building Practice",
]
SURNAMES = ["Halvorsen", "Okafor", "Brennan", "Castellano", "Duarte", "Ishikawa", "Lindqvist", "Marsh", "Oduya", "Pelletier"]
INITIALS = ["M.", "T.", "R.", "A.", "K.", "J.", "S.", "L."]
TITLE_WORDS = ["Dwelling", "Forms", "Cities", "Concrete", "Interwar", "Timber", "Courtyards", "Terraces", "Facades", "Plans", "Light", "Stone", "Civic", "Vernacular", "Density"]
PUBLISHERS = ["Marlow Architectural Press", "Brenmoor Books Ltd", "Ashgrove Publishing", "Calder & Finch Press", "Norwell Design Press", "Tessin Editions Ltd"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_entry(seed, n, j):
    author = f"{pick(SURNAMES, seed, n, f'a{j}')}, {pick(INITIALS, seed, n, f'i{j}')}"
    words = [pick(TITLE_WORDS, seed, n, f't{j}{k}') for k in range(3)]
    title = " ".join(dict.fromkeys(words))
    year = 1960 + h(seed, n, f'y{j}') % 65
    publisher = pick(PUBLISHERS, seed, n, f'p{j}')
    assigned = "yes" if h(seed, n, f'as{j}') % 2 == 0 else "no"
    return {"author": author, "title": title, "year": year, "publisher": publisher, "assigned": assigned}


def cue_for(assigned, idx, seed, n):
    if assigned == "yes":
        opts = ["assigned for outside reading", "outside reading: yes"]
    else:
        opts = ["reference only", "outside reading: no"]
    return opts[h(seed, n, f'cue{idx}') % 2]


def render(facts, seed, n):
    course = facts["course"]
    entries = facts["entries"]
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Course packet: {course}")
        lines.append("Ref | Author | Title | Year | Publisher | Status")
        for i, e in enumerate(entries):
            yr = str(e["year"])
            lines.append(f"R{i+1} | {e['author']} | {e['title']} | {yr} | {e['publisher']} | {cue_for(e['assigned'], i, seed, n)}")
    elif style == 1:
        lines.append(f"This packet covers {course}.")
        for i, e in enumerate(entries):
            lines.append(f"Item {i+1}: {e['title']} by {e['author']}, published {e['year']} by {e['publisher']}; {cue_for(e['assigned'], i, seed, n)}.")
    else:
        lines.append("Document 1 - Course header")
        lines.append(f"Course: {course}")
        lines.append("Document 2 - Reading list")
        for i, e in enumerate(entries):
            lines.append(f"- {e['author']}, \"{e['title']}\" ({e['year']}), {e['publisher']}. {cue_for(e['assigned'], i, seed, n)}")
    return "\n".join(lines)


def build(seed, n):
    course = pick(TITLES, seed, n, "course")
    count = 2 + h(seed, n, "count") % 3
    entries = [make_entry(seed, n, j) for j in range(count)]
    facts = {"course": course, "entries": entries}
    text = render(facts, seed, n)
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build(args.seed, n)
        out = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
