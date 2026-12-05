"""Answer key for family s0745: archive decisions for a design asset log."""
from __future__ import annotations

PHOTO_EXT = {"jpg", "jpeg", "cr2", "nef", "raw", "heic"}
IMAGE_EXT = {"png", "svg", "gif", "tif", "tiff", "eps", "bmp"}
WORK_EXT = {"ai", "psd", "indd", "pdf", "fig", "sketch"}


def asset_class(file_name):
    if "." not in file_name:
        return "other"
    ext = file_name.rsplit(".", 1)[1].strip().lower()
    if ext in PHOTO_EXT:
        return "photo"
    if ext in IMAGE_EXT:
        return "image"
    if ext in WORK_EXT:
        return "work_product"
    return "other"


def answer(facts):
    seen = set()
    out_items = []
    counts = {"archive": 0, "archive_restricted": 0, "purge": 0,
              "remove_duplicate": 0, "keep_active": 0}
    cutoff = facts["purge_before"]
    for row in facts["items"]:
        if row["checksum"] in seen:
            action = "remove_duplicate"
        elif row["project_status"] == "active":
            action = "keep_active"
        elif row["usage_rights"] == "restricted":
            action = "archive_restricted"
        elif row["project_status"] == "cancelled" and row["last_modified"] < cutoff:
            action = "purge"
        else:
            action = "archive"
        seen.add(row["checksum"])
        counts[action] += 1
        out_items.append({
            "file_name": row["file_name"],
            "asset_class": asset_class(row["file_name"]),
            "action": action,
        })
    return {
        "studio": facts["studio"],
        "items": out_items,
        "archived_count": counts["archive"] + counts["archive_restricted"],
        "purged_count": counts["purge"],
        "duplicate_count": counts["remove_duplicate"],
        "active_count": counts["keep_active"],
    }
