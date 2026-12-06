from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    materials = facts.get("materials", [])
    total_items = len(materials)
    items_out = []
    assigned_count = 0
    assigned_pages = 0

    for mat in materials:
        topic_match = mat.get("topic_match")
        availability = mat.get("availability")
        page_count = int(mat.get("pages", 0))

        if topic_match == "yes" and availability in ("library_reserve", "digital_open"):
            rel_status = "core_required"
            decision = "include"
        elif topic_match == "yes" and availability == "interlibrary_loan":
            rel_status = "supplementary"
            decision = "include"
        else:
            rel_status = "excluded"
            decision = "omit"

        if decision == "include":
            assigned_count += 1
            assigned_pages += page_count

        items_out.append({
            "item_id": str(mat.get("item_id", "")),
            "title": str(mat.get("title", "")),
            "material_type": str(mat.get("material_type", "")),
            "page_count": page_count,
            "relevance_status": rel_status,
            "assignment_decision": decision,
        })

    estimated_minutes = assigned_pages * 4

    return {
        "course_code": str(facts.get("course_code", "")),
        "assignment_title": str(facts.get("assignment_title", "")),
        "total_items": total_items,
        "assigned_items_count": assigned_count,
        "total_assigned_pages": assigned_pages,
        "estimated_reading_minutes": estimated_minutes,
        "items": items_out,
    }
