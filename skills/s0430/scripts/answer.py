from __future__ import annotations


def answer(facts: dict) -> dict:
    s = facts["system"]
    dc = float(s["dc_kwp"])
    gti = float(facts["irradiance"]["annual_gti_kwh_per_m2"])
    L = facts["losses"]
    keep = 1.0
    for k in ("soiling_pct", "temperature_pct", "wiring_pct", "mismatch_pct"):
        keep *= 1.0 - float(L[k]) / 100.0
    dc_energy = dc * gti * keep
    ac_energy = dc_energy * float(facts["inverter_efficiency_pct"]) / 100.0
    specific_yield = ac_energy / dc
    pr = round(specific_yield / gti, 4)
    dom = facts["dominant_loss"]
    note = {
        "soiling": "loss-dominant-soiling",
        "temperature": "loss-dominant-temperature",
        "wiring": "loss-dominant-wiring",
    }.get(dom, "no-dominant-loss")
    return {
        "system_name": s["name"],
        "annual_ac_energy_kwh": round(ac_energy, 1),
        "performance_ratio": pr,
        "specific_yield_kwh_per_kwp": round(specific_yield, 1),
        "optimization_note": note,
    }
