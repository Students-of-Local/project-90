from __future__ import annotations


def answer(facts: dict) -> dict:
    layers = []
    for layer in facts["layers"]:
        span = round(layer["x_max"] - layer["x_min"], 6)
        layers.append({
            "layer_name": layer["layer_name"],
            "polarity": layer["polarity"],
            "aperture_count": int(layer["aperture_count"]),
            "feature_count": int(layer["feature_count"]),
            "coordinate_span": span,
        })
    return {
        "board_name": facts["board"]["name"],
        "units": facts["board"]["units"],
        "layers": layers,
    }
