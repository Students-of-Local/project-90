from __future__ import annotations


def answer(facts: dict) -> dict:
    skew = facts["skew_bias"]
    path = facts["atmospheric_path_radiance"]
    trans = facts["transmittance"]
    corrected = []
    for band in facts["bands"]:
        value = (band["raw_value"] - skew - path) / trans
        corrected.append({
            "band_name": band["band_name"],
            "corrected_value": round(value, 4),
        })
    return {"scene": facts["scene"], "corrected_bands": corrected}
