from __future__ import annotations


def answer(facts: dict) -> dict:
    discrepancies = []
    if facts["record_lot"] != facts["cert_lot"]:
        discrepancies.append("lot_mismatch")
    if facts["record_block"] != facts["cert_block"]:
        discrepancies.append("block_mismatch")
    if abs(float(facts["record_acres"]) - float(facts["cert_acres"])) > 1e-9:
        discrepancies.append("acreage_mismatch")
    if not discrepancies:
        discrepancies = ["none"]
    matches = "yes" if discrepancies == ["none"] else "no"
    return {"matches": matches, "parcel_id": facts["parcel_id"], "discrepancies": discrepancies}
