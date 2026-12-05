from __future__ import annotations


def answer(facts):
    f = facts
    d_change = (f["target_vertex_mm"] - f["measured_vertex_mm"]) / 1000.0
    m_sph = f["measured_sphere"]
    denom = 1.0 - d_change * m_sph
    corrected_sphere = round(m_sph / denom, 2)
    corrected_cylinder = round(f["measured_cylinder"], 2)
    return {
        "patient_name": f["patient_name"],
        "eye": f["eye"],
        "corrected_sphere": corrected_sphere,
        "corrected_cylinder": corrected_cylinder,
        "corrected_axis": int(f["measured_axis"]),
    }
