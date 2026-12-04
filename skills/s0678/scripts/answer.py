"""Reference answer for family s0678: compile an outside-reading bibliography."""
from __future__ import annotations

import unicodedata

SPECIALIZED = ("journal_article", "monograph", "government_report")


def _letters(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s.lower() if c.isalnum() and not unicodedata.combining(c))


def _norm(s):
    return " ".join(str(s).split()).casefold()


def answer(facts):
    topic = facts["assignment_topic"]
    earliest = facts["earliest_year"]
    max_pages = facts["max_pages"]
    items = facts["items"]
    seen = set()
    decisions = []
    for it in items:
        key = (_norm(it["title"]), _norm(it["author"]))
        if key in seen:
            d = "duplicate"
        elif it["topic"] != topic:
            d = "wrong_topic"
        elif it["source_type"] not in SPECIALIZED:
            d = "not_specialized"
        elif it["year"] < earliest:
            d = "too_old"
        elif it["pages"] > max_pages:
            d = "too_long"
        else:
            d = "include"
        seen.add(key)
        decisions.append(d)
    inc = [i for i, d in enumerate(decisions) if d == "include"]
    inc.sort(key=lambda i: (_letters(items[i]["author"]), items[i]["year"], _letters(items[i]["title"]), i))
    pos = [0] * len(items)
    for rank, i in enumerate(inc, start=1):
        pos[i] = rank
    entries = [
        {"title": items[i]["title"], "decision": decisions[i], "position": pos[i]}
        for i in range(len(items))
    ]
    return {"entries": entries, "included_count": len(inc)}
