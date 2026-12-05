from __future__ import annotations


def answer(facts):
    t = float(facts["material"]["thickness_mm"])
    b = facts["settings_basis"]
    amps = round(float(b["amps_per_mm"]) * t, 2)
    volts = round(float(b["volts_base"]) + float(b["volts_per_mm"]) * t, 2)
    loss = float(b["travel_loss_per_mm_pct"]) / 100.0
    travel = float(b["travel_mm_per_min_base"]) * (1 - loss * (t - 1))
    travel = round(travel, 2)
    gas = round(float(b["gas_flow_lpm_per_mm"]) * t, 2)
    return {
        "work_order": facts["job"]["work_order"],
        "part_name": facts["job"]["part_name"],
        "amperage_a": amps,
        "voltage_v": volts,
        "travel_mm_per_min": travel,
        "gas_flow_lpm": gas,
    }
