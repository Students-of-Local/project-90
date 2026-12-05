from __future__ import annotations


def answer(facts: dict) -> dict:
    delivery = facts["delivery"]
    master = facts["master"]
    return {
        "publication_title": facts["publication"]["title"],
        "master_file": master["file_name"],
        "format": master["format"],
        "page_count": int(master["page_count"]),
        "color_mode": master["color_mode"],
        "delivery_method": delivery["method"],
        "tracking_required": delivery["tracking_required"] == "yes",
        "transfer_size_mb": float(delivery["transfer_size_mb"]),
        "printer_name": facts["printer"]["name"],
        "printer_contact": facts["printer"]["contact_email"],
        "ship_date": facts["schedule"]["ship_date"],
        "due_date": facts["schedule"]["due_date"],
    }
