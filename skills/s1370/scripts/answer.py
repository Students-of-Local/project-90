from __future__ import annotations


def answer(facts: dict) -> dict:
    h = float(facts["heat_input_kj_mm"])
    eff = float(facts["arc_efficiency"])
    v = float(facts["voltage_v"])
    amps = h * 1000.0 * 60.0 / (eff * v)
    travel = (eff * v * amps) / (h * 1000.0)
    return {
        "job_id": facts["job_id"],
        "process": facts["process"],
        "base_metal": facts["base_metal"],
        "thickness_mm": float(facts["thickness_mm"]),
        "amperage_a": round(amps, 1),
        "voltage_v": v,
        "wire_feed_m_min": float(facts["wire_feed_m_min"]),
        "travel_speed_mm_s": round(travel, 1),
        "gas_flow_l_min": float(facts["gas_flow_l_min"]),
    }
