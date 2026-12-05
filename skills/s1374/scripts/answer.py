"""Answer key for s1374: prepress page make-up (enter, size, position, arrange)."""


def answer(facts):
    tw = int(facts["page_width_pt"]) - int(facts["margin_left_pt"]) - int(facts["margin_right_pt"])
    bottom = int(facts["page_height_pt"]) - int(facts["margin_bottom_pt"])
    top = int(facts["margin_top_pt"])
    pct = int(facts["char_width_pct"])
    lead = int(facts["leading_add_pt"])
    gap = int(facts["gap_pt"])
    mn = int(facts["min_size_pt"])
    left = int(facts["margin_left_pt"])
    page = 1
    y = top
    count = 0
    out = []
    for b in facts["blocks"]:
        chars = max(1, int(b["chars"]))
        req = int(b["requested_size_pt"])
        fit_size = (tw * 100) // (chars * pct)
        raw = min(req, fit_size)
        if raw >= mn:
            size = raw
            status = "as_requested" if raw == req else "reduced"
        else:
            size = mn
            status = "set_to_minimum"
        num = chars * size * pct
        den = 100 * tw
        lines = max(1, -((-num) // den))
        height = lines * (size + lead)
        if count > 0 and (b["start"] == "new_page" or y + height > bottom):
            page += 1
            y = top
            count = 0
        out.append({
            "text": b["text"],
            "size_pt": size,
            "lines": lines,
            "page": page,
            "x_pt": left + int(b["indent_pt"]),
            "y_pt": y,
            "fit": status,
        })
        y = y + height + gap
        count += 1
    return {
        "job_name": facts["job_name"],
        "page_count": page,
        "text_width_pt": tw,
        "blocks": out,
    }
