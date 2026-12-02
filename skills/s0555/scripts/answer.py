from __future__ import annotations


def answer(facts):
    return {
        "plot_id": facts["plot_id"],
        "latitude": float(facts["latitude"]),
        "longitude": float(facts["longitude"]),
        "datum": facts["datum"],
        "source": facts["source"],
    }
