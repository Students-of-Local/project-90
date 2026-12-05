"""Answer key for s0745: archive intake decisions for a design studio register."""
from __future__ import annotations


def _decide(f, stale_before):
    if f["license"] == "license expired":
        return "hold_for_rights", "none"
    kind = f["kind"]
    if kind == "duplicate copy":
        return "delete", "none"
    if kind == "working draft":
        if f["last_modified"] < stale_before:
            return "archive", "source_files"
        return "keep_active", "none"
    if kind == "final artwork":
        if f["approval"] == "signed off":
            return "archive", "finals"
        return "keep_active", "none"
    # photo
    return "archive", "photos"


def answer(facts):
    stale_before = facts["stale_before"]
    out = []
    counts = {"archive": 0, "delete": 0, "hold_for_rights": 0, "keep_active": 0}
    for f in facts["files"]:
        action, folder = _decide(f, stale_before)
        counts[action] += 1
        out.append({"file_name": f["file_name"], "action": action, "folder": folder})
    return {
        "files": out,
        "archived_count": counts["archive"],
        "deleted_count": counts["delete"],
        "held_count": counts["hold_for_rights"],
        "kept_active_count": counts["keep_active"],
    }
