from __future__ import annotations


def answer(facts):
    backups = []
    total = 0
    complete = 0
    for it in facts["items"]:
        kind = "program" if it["kind"] == "program" else "parameter_set"
        status = "complete" if it["checksum_ok"] == "yes" else "incomplete"
        if status == "complete":
            complete += 1
        total += it["size_bytes"]
        backups.append({
            "item_name": it["name"],
            "item_kind": kind,
            "backup_file": it["backup_file"],
            "source_version": it["version"],
            "size_bytes": it["size_bytes"],
            "status": status,
        })
    return {
        "controller": facts["controller"],
        "backups": backups,
        "total_bytes": total,
        "complete_count": complete,
    }
