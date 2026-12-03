import argparse
import hashlib
import json
import sys

UNITS = [
    ("ethics", "ethics"),
    ("metaphysics", "metaphysics"),
    ("epistemology", "epistemology"),
    ("philosophy_of_religion", "philosophy of religion"),
    ("comparative_religion", "comparative religion"),
]
FORMATS = [
    ("monograph", "monograph"),
    ("journal_article", "journal article"),
    ("anthology_chapter", "chapter in edited volume"),
    ("textbook", "textbook"),
    ("encyclopedia_entry", "encyclopedia entry"),
]
AVAIL = [
    ("on_shelf", "on the shelf"),
    ("interlibrary_loan", "interlibrary loan"),
    ("not_available", "out of print"),
]
AUTHORS = ["Halvorsen", "Brandt", "Ng", "Abernathy", "Soto", "Lindqvist",
           "Okafor", "Marchetti", "Duval", "Iwasaki", "Petrov", "Castellano"]
TITLES = ["Time and Particulars", "Causation Revisited", "Introduction to Moral Thought",
          "Pilgrimage and Place", "Ritual Across Borders", "World Religions: A Survey",
          "Sacred Texts in Transit", "Knowledge Without Certainty", "The Limits of Reason",
          "Virtue and Its Critics", "Necessity in Motion", "Faith and Argument"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seq, seed, n, k):
    return seq[h(seed, n, k) % len(seq)]


def fmt_num(v, seed, n, k):
    if v >= 1000 and h(seed, n, k) % 2 == 0:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    unit_key, unit_cue = pick(UNITS, seed, n, 0)
    page_limit = 100 + (h(seed, n, 1) % 40) * 10
    earliest = 1975 + h(seed, n, 2) % 30
    count = 3 + h(seed, n, 3) % 3
    cands = []
    used = set()
    for i in range(count):
        author = pick(AUTHORS, seed, n, 10 + i)
        title = pick(TITLES, seed, n, 20 + i)
        if (author, title) in used:
            title = title + " Revisited"
        used.add((author, title))
        year = 1965 + h(seed, n, 30 + i) % 60
        pages = 20 + h(seed, n, 40 + i) % 260
        topic_key, topic_cue = pick(UNITS, seed, n, 50 + i) if h(seed, n, 60 + i) % 3 else (unit_key, unit_cue)
        fmt_key, fmt_cue = pick(FORMATS, seed, n, 70 + i)
        av_key, av_cue = pick(AVAIL, seed, n, 80 + i)
        cands.append({
            "author": author, "title": title, "year": year, "pages": pages,
            "topic": topic_key, "topic_cue": topic_cue,
            "format": fmt_key, "format_cue": fmt_cue,
            "availability": av_key, "av_cue": av_cue,
        })
    facts = {
        "unit": unit_key,
        "page_limit": page_limit,
        "earliest_year": earliest,
        "candidates": [{k: v for k, v in c.items() if k not in ("topic_cue", "format_cue", "av_cue")} for c in cands],
    }
    lines = []
    lines.append(f"Outside reading request. Unit subject: {unit_cue}.")
    lines.append(f"Page limit for the unit: {fmt_num(page_limit, seed, n, 90)} pages total.")
    lines.append(f"Only sources published in {earliest} or later.")
    lines.append("Catalog export:")
    for i, c in enumerate(cands):
        yr = c["year"]
        pg = fmt_num(c["pages"], seed, n, 100 + i)
        if h(seed, n, 110 + i) % 2:
            lines.append(f"{i + 1}. {c['author']}, \"{c['title']}\", {yr}, {pg} pp; subject {c['topic_cue']}; {c['format_cue']}; {c['av_cue']}.")
        else:
            lines.append(f"{i + 1}. {c['title']} by {c['author']} ({yr}), {pg} pages. Topic: {c['topic_cue']}. Kind: {c['format_cue']}. Status: {c['av_cue']}.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 676
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t{sample_no}-{n:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
