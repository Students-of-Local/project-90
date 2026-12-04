"""Answer key for s0162: work out required import documents, compile good ones, request the rest."""
from __future__ import annotations

CANON = [
    "commercial_invoice",
    "packing_list",
    "bill_of_lading",
    "air_waybill",
    "truck_manifest",
    "certificate_of_origin",
    "health_certificate",
    "mill_certificate",
]
CARGO_CONTROL = {"sea": "bill_of_lading", "air": "air_waybill", "truck": "truck_manifest"}
CARRIER_DOCS = {"bill_of_lading", "air_waybill", "truck_manifest"}


def required_for(facts):
    need = {"commercial_invoice", "packing_list", CARGO_CONTROL[facts["mode"]]}
    if facts["preference_claim"] == "claimed":
        need.add("certificate_of_origin")
    if facts["goods_category"] == "food_product":
        need.add("health_certificate")
    elif facts["goods_category"] == "steel_product":
        need.add("mill_certificate")
    return [d for d in CANON if d in need]


def answer(facts):
    req = required_for(facts)
    recv = facts["received_documents"]
    chosen = {}
    for i, d in enumerate(recv):
        t = d["doc_type"]
        if t not in req:
            continue
        if t not in chosen:
            chosen[t] = i
        elif recv[chosen[t]]["condition"] == "defective" and d["condition"] == "complete":
            chosen[t] = i
    review = []
    for i, d in enumerate(recv):
        t = d["doc_type"]
        if t in chosen and chosen[t] == i:
            disp = "compile" if d["condition"] == "complete" else "replace"
        else:
            disp = "set_aside"
        review.append({"reference": d["reference"], "disposition": disp})
    compiled = []
    requests = []
    for t in req:
        if t not in chosen:
            reason = "missing"
        elif recv[chosen[t]]["condition"] == "defective":
            reason = "defective"
        else:
            compiled.append(t)
            continue
        requests.append({
            "document": t,
            "send_to": "carrier" if t in CARRIER_DOCS else "exporter",
            "reason": reason,
        })
    return {
        "shipment_ref": facts["shipment_ref"],
        "importer": facts["importer"],
        "exporter": facts["exporter"],
        "carrier": facts["carrier"],
        "required_documents": req,
        "file_review": review,
        "compiled_documents": compiled,
        "requests": requests,
        "compiled_count": len(compiled),
        "request_count": len(requests),
        "ready_to_file": len(requests) == 0,
    }
