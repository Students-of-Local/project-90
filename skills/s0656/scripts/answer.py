"""Reference answer for s0656: compile a reading-list bibliography."""
from __future__ import annotations

import unicodedata


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.casefold().split())


def answer(facts):
    recs = facts["records"]
    kw = {}
    for row in facts["unit_keywords"]:
        k = _norm(row["keyword"])
        w = int(row["week"])
        if k not in kw or w < kw[k]:
            kw[k] = w
    min_year = facts["min_year"]
    budget = facts["page_budget"]
    online_only = facts["online_only"] == "yes"
    titles = [_norm(r["title"]) for r in recs]
    decisions = []
    weeks = []
    running = 0
    for i, r in enumerate(recs):
        dup = False
        for j, o in enumerate(recs):
            if j == i or titles[j] != titles[i]:
                continue
            if o["year"] > r["year"] or (o["year"] == r["year"] and j < i):
                dup = True
                break
        matched = []
        for h in r["subject_headings"]:
            hn = _norm(h)
            if hn in kw and hn not in matched:
                matched.append(hn)
        week = 0
        if dup:
            d = "exclude_duplicate"
        elif r["source_type"] == "web_page":
            d = "exclude_not_scholarly"
        elif r["year"] < min_year:
            d = "exclude_too_old"
        elif r["access"] == "not_held" or (r["access"] == "library_print" and online_only):
            d = "exclude_unavailable"
        elif not matched:
            d = "exclude_off_topic"
        elif running + r["pages"] > budget:
            d = "exclude_over_budget"
        else:
            running += r["pages"]
            d = "core" if len(matched) >= 2 else "supplementary"
            week = min(kw[m] for m in matched)
        decisions.append(d)
        weeks.append(week)
    kept = [i for i, d in enumerate(decisions) if d in ("core", "supplementary")]
    kept.sort(key=lambda i: (weeks[i], _norm(recs[i]["author"]), recs[i]["year"], _norm(recs[i]["title"])))
    rank = {i: n + 1 for n, i in enumerate(kept)}
    entries = []
    for i, r in enumerate(recs):
        entries.append({
            "author": r["author"],
            "title": r["title"],
            "venue": r["venue"],
            "year": int(r["year"]),
            "pages": int(r["pages"]),
            "decision": decisions[i],
            "week": weeks[i],
            "rank": rank.get(i, 0),
        })
    return {
        "unit_title": facts["unit_title"],
        "entries": entries,
        "included_count": len(kept),
        "core_count": sum(1 for i in kept if decisions[i] == "core"),
        "total_pages": sum(recs[i]["pages"] for i in kept),
    }
