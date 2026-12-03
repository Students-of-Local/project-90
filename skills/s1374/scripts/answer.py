from __future__ import annotations


def answer(facts):
    blocks = []
    for b in facts["blocks"]:
        start = b["start_size_pt"]
        act = b["action"]
        val = b["action_value_pt"]
        if act == "increase":
            final = start + val
        elif act == "decrease":
            final = start - val
        elif act == "set":
            final = val
        else:
            final = start
        blocks.append({
            "block_id": b["block_id"],
            "x_pt": b["x_pt"],
            "y_pt": b["y_pt"],
            "final_size_pt": final,
        })
    return {"job_name": facts["job_name"], "blocks": blocks}
