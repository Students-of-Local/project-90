from __future__ import annotations

import math


def answer(facts: dict) -> dict:
    dc_kw = facts["module_count"] * facts["module_rated_w"] / 1000.0
    pr = (
        (1 - facts["system_loss_percent"] / 100.0)
        * (1 - facts["temperature_loss_percent"] / 100.0)
        * (facts["inverter_efficiency_percent"] / 100.0)
    )
    pr = round(pr, 4)
    energy = dc_kw * facts["annual_poa_irradiation_kwh_m2"] * pr
    cf = energy / (dc_kw * 8760.0) * 100.0
    return {
        "system_name": facts["system_name"],
        "dc_capacity_kw": round(dc_kw, 1),
        "annual_ac_energy_kwh": round(energy, 1),
        "capacity_factor_percent": round(cf, 1),
        "performance_ratio": pr,
    }
