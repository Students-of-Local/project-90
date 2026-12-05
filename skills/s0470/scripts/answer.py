"""Answer key for s0470: photoplot tape job from a final layout release sheet."""
from __future__ import annotations

POLARITY = {"signal": "positive", "silkscreen": "positive", "plane": "negative", "soldermask": "negative"}
FILM = [(12, 18, "film_12x18"), (18, 24, "film_18x24"), (24, 36, "film_24x36")]
MASK = [(5, "mask_5x5"), (7, "mask_7x7"), (9, "mask_9x9")]


def _stock(medium, width, height):
    nw = round(float(width) + 2.0, 4)
    nh = round(float(height) + 2.0, 4)
    if medium == "film":
        for a, b, name in FILM:
            if (nw <= a and nh <= b) or (nw <= b and nh <= a):
                return name
    else:
        for n, name in MASK:
            if nw <= n and nh <= n:
                return name
    return "oversize"


def _mirror(emulsion, side):
    if emulsion == "emulsion_down":
        return "mirrored" if side == "bottom" else "right_reading"
    return "right_reading" if side == "bottom" else "mirrored"


def answer(facts):
    layers = facts["layers"]
    plotted = [i for i, l in enumerate(layers) if l["function"] != "drill"]
    ranked = sorted(plotted, key=lambda i: layers[i]["stack_position"])
    order = {idx: n + 1 for n, idx in enumerate(ranked)}
    out_layers = []
    for i, l in enumerate(layers):
        if i in order:
            out_layers.append({
                "file_name": l["file_name"],
                "action": "plot",
                "polarity": POLARITY[l["function"]],
                "mirror": _mirror(facts["emulsion"], l["side"]),
                "plot_order": order[i],
            })
        else:
            out_layers.append({
                "file_name": l["file_name"],
                "action": "skip",
                "polarity": "none",
                "mirror": "none",
                "plot_order": 0,
            })
    total = sum(layers[i]["records"] for i in plotted)
    cap = facts["reel_capacity"]
    reels = -(-total // cap) if cap > 0 else 0
    release = "write_tapes" if (facts["design_status"] == "final" and facts["open_drc"] == 0) else "hold"
    return {
        "board_name": facts["board_name"],
        "release": release,
        "tape_format": "rs274x" if facts["plotter_input"] == "rs274x" else "rs274d_with_aperture_file",
        "film_stock": _stock(facts["medium"], facts["board_width_in"], facts["board_height_in"]),
        "layers": out_layers,
        "media_total": len(plotted) * facts["film_sets"],
        "tape_records_total": total,
        "reels": reels,
    }
