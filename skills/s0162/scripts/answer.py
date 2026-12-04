"""Answer key for s0162: decide request / compile / on_file / not_required per import document."""
from __future__ import annotations

PARTY = {
    "commercial_invoice": "seller",
    "packing_list": "seller",
    "certificate_of_origin": "exporter",
    "bill_of_lading": "carrier",
    "air_waybill": "carrier",
    "truck_manifest": "carrier",
    "power_of_attorney": "importer",
    "importer_security_filing": "importer",
}


def _required(doc_type: str, mode: str, preference: str) -> bool:
    if doc_type in ("commercial_invoice", "packing_list", "power_of_attorney"):
        return True
    if doc_type == "certificate_of_origin":
        return preference == "yes"
    if doc_type in ("bill_of_lading", "importer_security_filing"):
        return mode == "ocean"
    if doc_type == "air_waybill":
        return mode == "air"
    if doc_type == "truck_manifest":
        return mode == "truck"
    return False


def answer(facts):
    mode = facts["transport_mode"]
    pref = facts["claims_preference"]
    docs = []
    open_items = 0
    for d in facts["documents"]:
        t = d["doc_type"]
        status = d["status"]
        if not _required(t, mode, pref):
            action, party = "not_required", "none"
        elif status == "received":
            action, party = "on_file", "none"
        elif status == "data_only":
            action, party = "compile", "none"
        else:
            action, party = "request", PARTY[t]
        if action in ("compile", "request"):
            open_items += 1
        docs.append({"doc_type": t, "action": action, "request_from": party})
    return {
        "shipment_ref": facts["shipment_ref"],
        "importer": facts["importer"],
        "documents": docs,
        "open_items": open_items,
    }
