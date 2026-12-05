"""Reference answer for s1374: page makeup (enter text, alter size, position blocks)."""
from __future__ import annotations


def answer(facts):
    depth = int(facts["page_depth_pt"])
    gap = int(facts["gap_pt"])
    add = int(facts["leading_add_pt"])
    page = 1
    y = 0
    out = []
    for b in facts["blocks"]:
        size = int(b["size_pt"])
        delta = int(b["delta_pt"])
        change = b["change"]
        if change == "enlarge":
            new_size = size + delta
        elif change == "reduce":
            new_size = max(1, size - delta)
        else:
            new_size = size
        leading = new_size + add
        height = int(b["lines"]) * leading
        if y > 0 and y + height > depth:
            page += 1
            y = 0
        out.append({
            "name": b["name"],
            "text": b["text"],
            "new_size_pt": new_size,
            "leading_pt": leading,
            "page": page,
            "y_pt": y,
        })
        y += height + gap
    return {"job": facts["job_name"], "pages_used": page, "blocks": out}
