from __future__ import annotations


def answer(facts):
    layers = []
    for layer in facts["layers"]:
        layers.append({
            "layer": layer["name"],
            "mask_file": layer["mask_file"],
            "aperture_count": int(layer["apertures"]),
            "flash_count": int(layer["flashes"]),
        })
    return {"board": facts["board_name"], "layers": layers}
