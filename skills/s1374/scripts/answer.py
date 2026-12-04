from __future__ import annotations


def answer(facts):
    blocks = []
    for b in facts["blocks"]:
        blocks.append({
            "block": b["name"],
            "final_size_pt": round(b["start_size_pt"] + b["change_pt"], 4),
            "position": b["position"],
        })
    return {"page": facts["page_label"], "blocks": blocks}
