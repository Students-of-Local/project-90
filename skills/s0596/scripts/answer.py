from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    search_type = facts["search_type"]

    evidence: list[str] = ["deed_records"]
    if search_type in ("full_search", "two_owner_search", "current_owner_search"):
        evidence.append("open_mortgages_and_liens")

    if facts.get("check_taxes") == "yes":
        evidence.append("property_tax_status")

    if facts.get("check_judgments") == "yes":
        evidence.append("judgment_and_lien_docket")

    if facts.get("check_easements") == "yes":
        evidence.append("plat_and_easement_records")

    if search_type == "update_search":
        evidence.append("date_down_endorsement")

    parties_out = []
    for p in facts["parties"]:
        parties_out.append({
            "name": p["name"],
            "role": p["role"],
        })

    return {
        "order_number": facts["order_number"],
        "search_type_requested": search_type,
        "evidence_types_required": evidence,
        "property_description": {
          "parcel_id": facts["parcel_id"],
          "street_address": facts["street_address"],
          "legal_description": facts["legal_description"],
        },
        "parties": parties_out,
    }
