"""Answer key for s0854: MRI order review."""
from __future__ import annotations


def answer(facts):
    order = (facts["body_region"], facts["contrast"], facts["laterality"])
    review = []
    prescribed_codes = []
    for entry in facts["catalog"]:
        key = (entry["body_region"], entry["contrast"], entry["laterality"])
        hit = key == order
        review.append({"code": entry["code"], "decision": "prescribed" if hit else "not_prescribed"})
        if hit:
            prescribed_codes.append(entry["code"].strip())

    if not prescribed_codes:
        code_check = "no_catalog_match"
    elif facts["ordered_code"].strip() in prescribed_codes:
        code_check = "agrees"
    else:
        code_check = "conflicts"

    same = (
        facts["order_mrn"].strip() == facts["worklist_mrn"].strip()
        and facts["order_dob"].strip() == facts["worklist_dob"].strip()
    )
    identity = "match" if same else "mismatch"
    signature = "signed" if facts["signature"] == "signed" else "unsigned"

    if facts["implant"] == "mri_unsafe":
        safety = "implant_hold"
    elif facts["contrast"] != "none" and facts["egfr"] < 30:
        safety = "renal_hold"
    elif facts["implant"] == "mri_conditional":
        safety = "conditional_review"
    else:
        safety = "clear"

    if safety in ("implant_hold", "renal_hold"):
        final = "hold_for_safety"
    elif signature == "unsigned" or identity == "mismatch" or code_check != "agrees":
        final = "clarify_order"
    else:
        final = "confirmed"

    return {
        "catalog_review": review,
        "code_check": code_check,
        "identity_check": identity,
        "signature_check": signature,
        "safety_check": safety,
        "final_status": final,
    }
