import argparse
import hashlib
import json
import sys

TOPICS = ["comparative_politics", "international_relations", "political_theory", "american_politics", "public_policy"]
TOPIC_CUES = {
    "comparative_politics": ["comparative politics", "comparative government"],
    "international_relations": ["international relations", "world politics"],
    "political_theory": ["political theory", "political philosophy"],
    "american_politics": ["American politics", "U.S. government"],
    "public_policy": ["public policy", "policy analysis"],
}
KINDS = ["journal_article", "book", "book_chapter", "news_article", "blog_post"]
KIND_CUES = {
    "journal_article": ["journal article", "peer-reviewed article"],
    "book": ["scholarly book", "monograph"],
    "book_chapter": ["book chapter", "chapter in edited volume"],
    "news_article": ["newspaper article", "news article", "op-ed"],
    "blog_post": ["blog post", "blog entry"],
}
SURNAMES = ["Okafor", "Lindqvist", "Brandt", "van Dijk", "de Vries", "Abara", "Mbeki-Rao", "Ferreira", "Nakamura", "Quist", "Duarte", "Haddad"]
TITLES = ["Sanctions and Compliance", "Alliances Before the Cold War", "Why Summits Matter", "Trade Blocs in Practice", "Housing Vouchers Reconsidered", "Budget Rules and Voters", "Coalition Logics", "The Quiet Ballot", "Courts and Consent", "Border Regimes Compared", "Ethics of Delegation", "Local Tax Revolts"]


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def pick(seed, n, tag, options):
    v = int(h(f"{seed}-{n}-{tag}")[:12], 16)
    return options[v % len(options)]


def num(seed, n, tag, lo, hi):
    v = int(h(f"{seed}-{n}-{tag}")[:12], 16)
    return lo + v % (hi - lo + 1)


def fmt_num(x, commas):
    return f"{x:,}" if commas else str(x)


def build(seed, n):
    topic = pick(seed, n, "topic", TOPICS)
    min_year = num(seed, n, "miny", 2000, 2015)
    max_pages = num(seed, n, "maxp", 30, 90)
    commas = n % 2 == 0
    count = num(seed, n, "count", 4, 6)
    items = []
    for i in range(count):
        kind = pick(seed, n, f"kind{i}", KINDS)
        it_topic = topic if i % 3 != 2 else pick(seed, n, f"top{i}", TOPICS)
        year = num(seed, n, f"year{i}", min_year - 6, min_year + 10)
        pages = num(seed, n, f"pages{i}", 4, max_pages + 40)
        title = pick(seed, n, f"title{i}", TITLES)
        surname = pick(seed, n, f"sur{i}", SURNAMES)
        items.append({
            "title": title,
            "author_surname": surname,
            "year": year,
            "kind": kind,
            "topic": it_topic,
            "pages": pages,
        })
    if n % 4 == 1 and len(items) > 1:
        items.append(dict(items[0]))
    facts = {
        "assignment_topic": topic,
        "min_year": min_year,
        "max_pages": max_pages,
        "items": items,
    }
    lines = []
    tcue = pick(seed, n, "tcue", TOPIC_CUES[topic])
    lines.append(f"Reading-list request for next week, subfield {tcue}.")
    if n % 3 == 0:
        lines.append(f"Sources must be published in {min_year} or later and run no more than {fmt_num(max_pages, commas)} pages.")
    elif n % 3 == 1:
        lines.append(f"Requirements: year not earlier than {min_year}; length at most {max_pages} pages.")
    else:
        lines.append(f"Earliest acceptable year {min_year}. Maximum length {max_pages} pages (YTD window not applicable).")
    lines.append("Catalog export:")
    for i, it in enumerate(items, 1):
        kc = pick(seed, n, f"kc{i}", KIND_CUES[it["kind"]])
        tc = pick(seed, n, f"tc{i}", TOPIC_CUES[it["topic"]])
        pg = fmt_num(it["pages"], commas and it["pages"] >= 1000)
        if (n + i) % 2 == 0:
            lines.append(f"{i}. {it['title']} by {it['author_surname']} ({it['year']}), {kc}, catalogued under {tc}, {pg} pages.")
        else:
            lines.append(f"Entry {i}: {it['author_surname']}, \"{it['title']}\" - {kc}; {tc}; {it['year']}; {pg} pp.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(1, a.per_task + 1):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t648-{n - 1:02d}",
            "sample_no": 648,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
