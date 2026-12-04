import argparse
import hashlib
import json
import sys

TOPICS = ["seismology", "oceanography", "meteorology", "glaciology", "planetary_science"]
TOPIC_CUES = {
    "seismology": ["seismology", "earthquake"],
    "oceanography": ["oceanography", "ocean circulation"],
    "meteorology": ["meteorology", "weather forecasting"],
    "glaciology": ["glaciology", "ice sheets"],
    "planetary_science": ["planetary science", "planetary geology"],
}
FORMATS = ["journal_article", "book_chapter", "textbook", "agency_report", "website", "conference_abstract"]
FORMAT_CUES = {
    "journal_article": ["journal article", "peer-reviewed paper"],
    "book_chapter": ["book chapter", "chapter in edited volume"],
    "textbook": ["textbook", "course text"],
    "agency_report": ["agency report", "technical report"],
    "website": ["website", "web page"],
    "conference_abstract": ["conference abstract", "meeting abstract"],
}
AUTHORS = ["Okafor, N.", "Lindqvist, A.", "Mensah, P.", "Duarte, R.", "Halvorsen, J.",
           "Pemberton, C.", "Ito, M.", "Vance, E.", "Kowalczyk, D.", "Adeyemi, F."]
ISSUERS = ["Harbor Weather Service", "Fenwick Geological Survey", "Quillon Polar Institute"]
TITLE_A = ["Basal Melt Beneath Outlet Glaciers", "Aftershock Decay in Subduction Zones",
           "Surge Cycles in Valley Glaciers", "Tide Gauge Records of Basin Seiches",
           "Rapid Slip Models", "Ice Sheet Mass Balance Primer", "Coastal Wind Outlook",
           "Crater Chronology on Mars", "Thermohaline Overturning Pathways", "Radar Sounding of Firn"]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_case(seed, n, task_idx):
    k = f"{seed}-{n}"
    topic = TOPICS[h(k + "t") % len(TOPICS)]
    earliest = 2000 + (h(k + "y") % 15)
    max_pages = 20 + (h(k + "p") % 40)
    k_count = 4 + (h(k + "c") % 4)
    sources = []
    for i in range(k_count):
        kk = f"{k}-s{i}"
        if h(kk + "a") % 4 == 0:
            author = pick(ISSUERS, kk + "i")
        else:
            author = pick(AUTHORS, kk + "a")
        title = pick(TITLE_A, kk + "ti")
        year = earliest - 3 + (h(kk + "yr") % 16)
        pages = 3 + (h(kk + "pg") % 70)
        stopic_s = topic if h(kk + "tp") % 3 else pick(TOPICS, kk + "tq")
        fmt = pick(FORMATS, kk + "f")
        sources.append({"author": author, "title": title, "year": year, "pages": pages,
                        "topic": stopic_s, "format": fmt})
    # ensure a boundary case sometimes
    if h(k + "b") % 3 == 0 and sources:
        sources[0]["year"] = earliest
        sources[0]["pages"] = max_pages
        sources[0]["topic"] = topic
        sources[0]["format"] = "journal_article"
    facts = {"assignment_topic": topic, "earliest_year": earliest, "max_pages": max_pages,
             "sources": sources}

    tcue = pick(TOPIC_CUES[topic], k + "tc")
    lines = [f"Assignment brief: outside reading on {tcue}.",
             f"Acceptable publication year: {earliest} or later.",
             f"Page limit per reading: {max_pages} pages.", "Candidate catalog records:"]
    for i, s in enumerate(sources):
        fc = pick(FORMAT_CUES[s["format"]], k + f"fc{i}")
        tc = pick(TOPIC_CUES[s["topic"]], k + f"tcc{i}")
        if h(k + f"lay{i}") % 2:
            lines.append(f"- {s['author']} | {s['title']} | {s['year']} | {s['pages']} pp. | {tc} | {fc}")
        else:
            lines.append(f"{s['author']}, \"{s['title']}\", {s['year']}, {s['pages']} pages; catalogued as {tc}; {fc}.")
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t773-{n:02d}", "sample_no": 635, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_case(a.seed, n, 0)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
