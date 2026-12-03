from __future__ import annotations

KIND_ORDER = ("image", "photo", "work_product")


def answer(facts):
    items = facts["items"]
    entries = []
    filed = renamed = retired = 0
    total = 0
    for it in items:
        entries.append({
            "file_name": it["file_name"],
            "kind": it["kind"],
            "status": it["status"],
            "size_kb": int(it["size_kb"]),
        })
        total += int(it["size_kb"])
        if it["status"] == "filed":
            filed += 1
        elif it["status"] == "renamed":
            renamed += 1
        elif it["status"] == "retired":
            retired += 1
    return {
        "archive_name": facts["archive_name"],
        "review_date": facts["review_date"],
        "entries": entries,
        "filed_count": filed,
        "renamed_count": renamed,
        "retired_count": retired,
        "total_kb": total,
    }
