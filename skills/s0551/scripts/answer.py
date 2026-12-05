from __future__ import annotations


def answer(facts):
    corrections = []
    any_correction = False
    for b in facts["bands"]:
        raw = float(b["raw_value"])
        skew = float(b["skew_offset"])
        factor = float(b["atmospheric_transmittance_pct"]) / 100.0
        if skew != 0 or factor < 1.0:
            any_correction = True
        corrected = (raw - skew) / factor if factor > 0 else raw
        corrections.append({
            "band": b["band"],
            "raw_value": raw,
            "corrected_value": round(corrected, 4),
            "skew_offset": skew,
            "atmospheric_factor": round(factor, 4),
        })
    return {
        "sensor": facts["sensor"],
        "corrections": corrections,
        "correction_status": "corrected" if any_correction else "no_correction_needed",
    }
