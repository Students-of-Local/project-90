"""Answer key for s0854: review MRI physician orders and confirm or hold each exam."""
from __future__ import annotations

CODES = {
    "brain": ["70551", "70552", "70553"],
    "cervical_spine": ["72141", "72142", "72156"],
    "lumbar_spine": ["72148", "72149", "72158"],
    "shoulder": ["73221", "73222", "73223"],
    "knee": ["73721", "73722", "73723"],
    "abdomen": ["74181", "74182", "74183"],
}
IDX = {"without": 0, "with": 1, "with_and_without": 2}


def answer(facts):
    out = []
    for o in facts["orders"]:
        region = o["region"]
        contrast = o["contrast"]
        correct = CODES[region][IDX[contrast]]
        written = o["code_written"]
        if contrast == "without":
            egfr_check = "not_needed"
        elif o["egfr"] < 30:
            egfr_check = "low"
        else:
            egfr_check = "ok"
        if o["signed"] == "no":
            reason = "unsigned_order"
        elif o["patient_match"] == "no":
            reason = "patient_mismatch"
        elif written.strip() != correct:
            reason = "code_mismatch"
        elif region in ("shoulder", "knee") and o["laterality"] == "not_stated":
            reason = "laterality_missing"
        elif o["implant"] == "mr_unsafe":
            reason = "implant_unsafe"
        elif egfr_check == "low":
            reason = "egfr_low"
        else:
            reason = "none"
        out.append({
            "order_no": o["order_no"],
            "region": region,
            "contrast": contrast,
            "correct_code": correct,
            "code_written": written,
            "laterality": o["laterality"],
            "signed": o["signed"],
            "patient_match": o["patient_match"],
            "implant": o["implant"],
            "egfr_check": egfr_check,
            "decision": "confirm" if reason == "none" else "hold",
            "reason": reason,
        })
    return {"orders": out}
