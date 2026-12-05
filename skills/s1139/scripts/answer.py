from __future__ import annotations


def answer(facts: dict) -> dict:
    files = facts["files"]
    total = 0
    for f in files:
        total += int(f["pages"])
    return {
        "publication": facts["publication"],
        "printer": facts["printer"],
        "delivery_method": facts["method"],
        "dispatch_date": facts["dispatch_date"],
        "receipt_status": facts["receipt_status"],
        "file_count": len(files),
        "total_pages": total,
    }
