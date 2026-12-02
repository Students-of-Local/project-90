"""Reference answer for s0656: compile an outside-reading bibliography.

Conventions:
- include iff subject == course_topic, year >= min_year, format in scholarly set,
  and status == available.
- included records are ranked by (surname lowercase, year, record_id), 1-based.
- excluded records get position 0; entries keep the catalog order.
"""
from __future__ import annotations

SCHOLARLY = {"peer_reviewed_article", "monograph", "conference_paper"}


def answer(facts):
    topic = facts["course_topic"]
    min_year = facts["min_year"]
    records = facts["records"]
    flags = []
    for r in records:
        ok = (
            r["subject"] == topic
            and r["year"] >= min_year
            and r["format"] in SCHOLARLY
            and r["status"] == "available"
        )
        flags.append(ok)
    order = sorted(
        [i for i, ok in enumerate(flags) if ok],
        key=lambda i: (
            records[i]["author_surname"].lower(),
            records[i]["year"],
            records[i]["record_id"],
        ),
    )
    pos = {i: n + 1 for n, i in enumerate(order)}
    entries = []
    for i, r in enumerate(records):
        entries.append(
            {
                "record_id": r["record_id"],
                "decision": "include" if flags[i] else "exclude",
                "position": pos.get(i, 0),
            }
        )
    return {"entries": entries}
