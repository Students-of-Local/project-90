from __future__ import annotations


def answer(facts: dict) -> dict:
    discrepancies = []
    length_diff = abs(facts["program_length_mm"] - facts["target_length_mm"])
    if length_diff > facts["length_tolerance_mm"] + 1e-9:
        discrepancies.append({
            "field": "length",
            "specified": float(facts["target_length_mm"]),
            "programmed": float(facts["program_length_mm"]),
        })
    if abs(facts["program_diameter_mm"] - facts["target_diameter_mm"]) > 1e-9:
        discrepancies.append({
            "field": "diameter",
            "specified": float(facts["target_diameter_mm"]),
            "programmed": float(facts["program_diameter_mm"]),
        })
    verdict = "match" if not discrepancies else "mismatch"
    return {
        "part_number": facts["part_number"],
        "verdict": verdict,
        "discrepancies": discrepancies,
    }
