from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

FOLDER = {"photo": "photos", "image": "images", "work_product": "work_products"}


def _decide(f):
    if f["license"] == "licensed_expired":
        return "remove_license_expired"
    if f["duplicate"] == "yes":
        return "delete_duplicate"
    status = f["project_status"]
    if status == "active":
        return "keep_active"
    if status == "delivered":
        return "archive"
    if f["age_months"] >= 12:
        return "archive"
    return "review"


def answer(facts):
    out_files = []
    count = 0
    total = Decimal("0")
    for f in facts["files"]:
        decision = _decide(f)
        folder = FOLDER[f["kind"]] if decision == "archive" else "none"
        if decision == "archive":
            count += 1
            total += Decimal(str(f["size_mb"]))
        out_files.append({"name": f["name"], "decision": decision, "folder": folder})
    total = total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {
        "files": out_files,
        "archive_count": count,
        "archive_total_mb": float(total),
    }
