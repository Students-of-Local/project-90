"""Reference answer for s0648: screen candidate readings and compile the bibliography."""
from __future__ import annotations

NOT_SCHOLARLY = ("news_article", "blog_post")


def _norm(title):
    return " ".join(str(title).split()).casefold()


def answer(facts):
    topic = facts["assignment_topic"]
    min_year = facts["min_year"]
    max_pages = facts["max_pages"]
    seen = set()
    decisions = []
    for it in facts["items"]:
        if it["kind"] in NOT_SCHOLARLY:
            d = "not_scholarly"
        elif it["topic"] != topic:
            d = "wrong_topic"
        elif it["year"] < min_year:
            d = "too_old"
        elif it["pages"] > max_pages:
            d = "too_long"
        elif _norm(it["title"]) in seen:
            d = "duplicate"
        else:
            d = "include"
            seen.add(_norm(it["title"]))
        decisions.append(d)
    inc = [i for i, d in enumerate(decisions) if d == "include"]
    order = sorted(inc, key=lambda i: (facts["items"][i]["author_surname"].casefold(), facts["items"][i]["year"], i))
    rank = {idx: n + 1 for n, idx in enumerate(order)}
    out_items = []
    for i, it in enumerate(facts["items"]):
        out_items.append({
            "item": i + 1,
            "author_surname": it["author_surname"],
            "decision": decisions[i],
            "rank": rank.get(i, 0),
        })
    return {
        "items": out_items,
        "included_count": len(inc),
        "total_pages": sum(facts["items"][i]["pages"] for i in inc),
    }
