#!/usr/bin/env python3
"""Development case generator for family s0676.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No `expected` key. Deterministic for a given seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 676
TASK_ID = "6394"

TOPICS = ["ethics", "metaphysics", "epistemology", "philosophy_of_religion", "comparative_religion"]
TOPIC_CUES = {
    "ethics": ["ethics", "moral philosophy"],
    "metaphysics": ["metaphysics"],
    "epistemology": ["epistemology", "theory of knowledge"],
    "philosophy_of_religion": ["philosophy of religion"],
    "comparative_religion": ["comparative religion"],
}
KINDS = ["primary_text", "scholarly_study"]
KIND_CUES = {"primary_text": ["primary source", "original text"],
             "scholarly_study": ["secondary study", "scholarly study"]}
MEDIA = ["book", "journal_article", "web_page"]
MEDIA_CUES = {"book": ["monograph", "bound book"],
              "journal_article": ["journal article"],
              "web_page": ["web page", "website"]}
AVAIL = ["in_library", "open_access", "unavailable"]
AVAIL_CUES = {"in_library": ["held by the library", "on the shelf"],
              "open_access": ["open access"],
              "unavailable": ["not available", "out of print, no copy"]}

SURNAMES = ["Mill", "Hursthouse", "Foot", "Anselm", "Davies", "Okafor", "Lindqvist",
            "Tanaka", "Moreau", "Abara", "Brandt", "Quinones", "Halvorsen", "Mendel",
            "Iyer", "Castellano", "Weir", "Nakashima", "Dubois", "Rahimi"]
TITLE_WORDS_A = ["On", "Reason and", "Notes on", "The Limits of", "Essays on", "Foundations of",
                 "A Study of", "Toward", "Against", "Structures of"]
TITLE_WORDS_B = ["Virtue", "the Divine", "Belief", "Being", "Justification", "Duty",
                 "Scripture", "Causation", "Faith", "Mysticism", "Consciousness", "Pluralism"]


def digest(seed, n, tag):
    return hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()


def pick(seq, seed, n, tag):
    d = digest(seed, n, tag)
    return seq[int.from_bytes(d[:4], "big") % len(seq)]


def num(seed, n, tag, lo, hi):
    d = digest(seed, n, tag)
    return lo + int.from_bytes(d[:4], "big") % (hi - lo + 1)


def make_title(seed, n, i):
    a = pick(TITLE_WORDS_A, seed, n, f"ta{i}")
    b = pick(TITLE_WORDS_B, seed, n, f"tb{i}")
    return f"{a} {b}".replace("  ", " ")


def make_item(seed, n, i, topic):
    surname = pick(SURNAMES, seed, n, f"s{i}")
    title = make_title(seed, n, i)
    year = num(seed, n, f"y{i}", 1850, 2023)
    kind = pick(KINDS, seed, n, f"k{i}")
    medium = pick(MEDIA, seed, n, f"m{i}")
    avail = pick(AVAIL, seed, n, f"a{i}")
    return {"author_surname": surname, "title": title, "year": year, "topic": topic,
            "work_kind": kind, "medium": medium, "availability": avail}


def render_item(it, style):
    year = str(it["year"])
    kind_cue = KIND_CUES[it["work_kind"]][0]
    med_cue = MEDIA_CUES[it["medium"]][0]
    av_cue = AVAIL_CUES[it["availability"]][0]
    topic_cue = TOPIC_CUES[it["topic"]][0]
    if style == 0:
        return (f"- {it['author_surname']}, \"{it['title']}\" ({year}); catalogued under {topic_cue}; "
                f"{kind_cue}; {med_cue}; {av_cue}.")
    if style == 1:
        return (f"{it['author_surname']} wrote {it['title']} in {year}. It is filed under {topic_cue} "
                f"and is a {kind_cue} in {med_cue} form, {av_cue}.")
    return (f"Entry: {year} | {it['author_surname']} | {it['title']} | {topic_cue} | {kind_cue} | "
            f"{med_cue} | {av_cue}")


def build(seed, n):
    topic = pick(TOPICS, seed, n, "assign")
    earliest = pick([1950, 1970, 1990, 2000, 2010], seed, n, "earliest")
    count = 3 + num(seed, n, "count", 0, 3)
    items = [make_item(seed, n, i, pick(TOPICS, seed, n, f"it{i}") if i % 3 == 2 else topic)
             for i in range(count)]
    style = n % 3
    topic_cue = TOPIC_CUES[topic][0]
    head = (f"Outside-reading packet for {topic_cue} section. Earliest allowed year for scholarly "
            f"studies: {earliest}. Primary sources are exempt from the year rule.")
    if style == 0:
        body = "\n".join(render_item(it, (n + k) % 3) for k, it in enumerate(items))
        text = head + "\n\nCandidate sources:\n" + body
    elif style == 1:
        body = " ".join(render_item(it, (n + k) % 3) for k, it in enumerate(items))
        text = head + " Candidates follow. " + body
    else:
        body = "\n".join(render_item(it, (n + k) % 3) for k, it in enumerate(items))
        text = ("Doc A: reading list request.\n" + head + "\n\nDoc B: catalog extract\n" + body)
    facts = {"assignment_topic": topic, "earliest_year": earliest, "items": items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
