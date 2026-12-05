import argparse
import hashlib
import json

SAMPLE_NO = 1134

COMPANIES = [
    "Larkspur Hardware", "Mistral Ridge Outfitters", "Tamarind Row Bakery", "Ostrander Tool Works",
    "Bellwether Garden Club", "Quillon Depot", "Fennimore Dental Group", "Copperline Cycles",
    "Saltmarsh Books", "Northgate Credit Union", "Wrenfield Orchards", "Pinecrest Veterinary",
    "Alder Bay Marina", "Kestrel Outdoor Co", "Juniper Lane Cafe", "Brightwater Clinic",
    "Elmhurst Piano School", "Cinder Hill Brewing", "Oakhaven Realty", "Thistle Rowe Tailors",
    "Redfern Print Co-op", "Maple Quay Theatre", "Silverbirch Academy", "Granite Hollow Farm",
    "Lumen Street Gallery", "Foxglove Pharmacy", "Driftwood Surf Shop", "Highmoor Hiking Club",
    "Tidewater Insurance", "Amberly Florists", "Vantage Peak Fitness", "Rosewell Library Friends",
    "Harbor Supply Co", "Dunmore Hardware Co",
]
KINDS = ["Spring Catalog", "Annual Report", "Member Newsletter", "Product Brochure", "Event Program",
         "Menu Booklet", "Holiday Flyer", "Trail Guide", "Price List", "Course Prospectus"]

ELEMENTS = {
    "image_ppi": ["Hero photo", "Banner", "Lead photo", "Sidebar image", "Footer logo", "Product shot", "Map graphic"],
    "margin_mm": ["Text block", "Inside gutter frame", "Sidebar box", "Table frame", "Caption column"],
    "font_size_pt": ["Body text", "Masthead", "Pull quote", "Caption text", "Price table text", "Footnotes"],
    "bleed_mm": ["Cover edge", "Back cover", "Full-page photo", "Divider page edge"],
}
PROPS = ["image_ppi", "margin_mm", "font_size_pt", "bleed_mm"]
PROP_CUES = {
    "image_ppi": ["image resolution (ppi)", "effective ppi"],
    "margin_mm": ["inside margin (mm)", "margin"],
    "font_size_pt": ["body type size (pt)", "font size"],
    "bleed_mm": ["bleed (mm)", "bleed"],
}
STAGES = ["draft", "first_proof", "final_proof"]
STAGE_CUES = {
    "draft": ["draft", "FPO", "rough layout"],
    "first_proof": ["first proof", "proof 1"],
    "final_proof": ["final proof", "final"],
}
FB = ["approved", "change_requested", "no_comment"]
FB_CUES = {
    "approved": ["approved", "signed off", "OK as is"],
    "change_requested": ["change requested", "please revise", "revise"],
    "no_comment": ["no comment", "no feedback"],
}
REQ = {
    "image_ppi": [150, 200, 300, 300, 300, 350],
    "margin_mm": [10, 12, 12.5, 15, 18, 20],
    "font_size_pt": [8, 9, 10, 10.5, 11, 12, 14],
    "bleed_mm": [3, 3, 5, 6],
}
DELTA = {
    "image_ppi": [10, 24, 36, 60, 100],
    "margin_mm": [0.5, 1, 1.5, 2, 3],
    "font_size_pt": [0.5, 1, 2],
    "bleed_mm": [0.5, 1, 1.5, 2, 3],
}
PREFIXES = ["P", "N", "BR", "PG", "A", "M"]


def H(seed, s):
    return int(hashlib.sha256(f"{seed}-{s}".encode()).hexdigest()[:12], 16)


def num(x):
    x = round(x, 3)
    if x == int(x):
        return int(x)
    return x


def build_row(seed, i):
    g = seed * 10 + i
    key = lambda tag: H(seed, f"{i}-{tag}")
    pickk = lambda lst, tag: lst[key(tag) % len(lst)]
    clean = i in (3, 8)
    title = COMPANIES[g % len(COMPANIES)] + " " + pickk(KINDS, "kind")
    nitems = pickk([1, 2, 3, 3, 4, 4, 5, 6, 7, 8], "n")
    base_stage = pickk(STAGES, "bst")
    prefix = pickk(PREFIXES, "pre")
    page = 1 + key("p0") % 4
    seq = 0
    items = []
    for k in range(nitems):
        t = lambda tag: key(f"{k}-{tag}")
        adv = t("adv") % 3
        if k > 0 and adv > 0:
            page += adv
            seq = 0
        seq += 1
        prop = PROPS[t("prop") % 4]
        element = ELEMENTS[prop][t("el") % len(ELEMENTS[prop])]
        stage = base_stage if t("st") % 10 < 7 else STAGES[t("st2") % 3]
        if clean and prop == "image_ppi" and stage == "draft":
            stage = "first_proof"
        req = REQ[prop][t("req") % len(REQ[prop])]
        d = DELTA[prop][t("d") % len(DELTA[prop])]
        r = t("rel") % 20
        if clean:
            rel = "above" if (prop == "image_ppi" and r % 2 == 0) else "equal"
        else:
            rel = "below" if r < 7 else ("equal" if r < 13 else "above")
        if rel == "below":
            shown = max(req - d, 0)
        elif rel == "equal":
            shown = req
        else:
            shown = req + d
        if (not clean and prop == "image_ppi" and stage == "draft" and req > 72
                and t("fpo") % 2 == 0):
            shown = 72
        if clean:
            fb = "approved" if t("fb") % 2 == 0 else "no_comment"
        else:
            fb = FB[t("fb") % 3]
        items.append({
            "item_id": f"{prefix}{page}-{seq:02d}",
            "page": page,
            "element": element,
            "stage": stage,
            "property": prop,
            "shown_value": num(shown),
            "required_value": num(req),
            "feedback": fb,
            # surface texts
            "_stage_txt": STAGE_CUES[stage][t("stc") % len(STAGE_CUES[stage])],
            "_prop_txt": PROP_CUES[prop][t("prc") % len(PROP_CUES[prop])],
            "_fb_txt": FB_CUES[fb][t("fbc") % len(FB_CUES[fb])],
            "_zoom": ["100%", "200%", "150%", "400%"][t("zm") % 4],
        })
    job = 10000 + key("job") % 89999
    po = 40000 + key("po") % 50000
    run = [500, 1200, 2500, 5000, 12000, 25000][key("run") % 6]
    run_txt = f"{run:,}" if key("runfmt") % 2 == 0 else str(run)
    po_label = "PO" if key("pol") % 2 == 0 else "purchase order"
    ws = 1 + key("ws") % 9
    ctx = {"job": job, "po": po, "run": run_txt, "pol": po_label, "ws": ws}
    layout = g % 3
    if layout == 0:
        text = table_layout(title, items, ctx, key)
    elif layout == 1:
        text = prose_layout(title, items, ctx, key)
    else:
        text = packet_layout(title, items, ctx, key)
    facts_items = [{kk: v for kk, v in it.items() if not kk.startswith("_")} for it in items]
    return {
        "id": f"d-s{seed}-t{SAMPLE_NO}-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"job_title": title, "items": facts_items},
    }


def table_layout(title, items, c, key):
    ls = key("lab") % 2
    order_alt = key("ord") % 2
    labels = [
        {"id": "Line", "page": "Pg", "element": "Element", "zoom": "Zoom", "stage": "Stage",
         "prop": "Property", "shown": "Monitor shows", "req": "Spec", "fb": "Feedback"},
        {"id": "Item", "page": "Page", "element": "Layout element", "zoom": "Zoom", "stage": "Viewed at",
         "prop": "Check", "shown": "On screen", "req": "Required", "fb": "Reviewer"},
    ][ls]
    order = (["id", "page", "element", "zoom", "stage", "prop", "shown", "req", "fb"] if not order_alt else
             ["page", "id", "element", "prop", "stage", "req", "shown", "fb", "zoom"])
    lines = []
    if key("tpos") % 2 == 0:
        lines.append(f"{title} - monitor review log")
    else:
        lines.append(f"MONITOR REVIEW LOG / Job: {title}")
    lines.append(f"Job no. {c['job']} | {c['pol']} {c['po']} | Run {c['run']} copies | Station WS-{c['ws']}")
    lines.append("Pages viewed on the proof monitor and compared with the job instructions; the requirement column is taken from the job ticket.")
    lines.append("")
    lines.append(" | ".join(labels[f] for f in order))
    for it in items:
        vals = {
            "id": it["item_id"], "page": str(it["page"]), "element": it["element"], "zoom": it["_zoom"],
            "stage": it["_stage_txt"], "prop": it["_prop_txt"], "shown": str(it["shown_value"]),
            "req": str(it["required_value"]), "fb": it["_fb_txt"],
        }
        lines.append(" | ".join(vals[f] for f in order))
    lines.append("")
    lines.append("Operator: apply the needed changes in the layout file, then re-view the page on the monitor before the next pass.")
    return "\n".join(lines)


def prose_layout(title, items, c, key):
    if key("tpos") % 2 == 0:
        intro = (f"{title}: monitor pass notes for job {c['job']}, {c['pol']} {c['po']}, run of {c['run']} copies. "
                 f"Each page was viewed on the proof monitor at workstation {c['ws']} and compared with the job instructions and the client's comments.")
    else:
        intro = (f"Notes from the monitor pass on job {c['job']} ({title}), {c['pol']} {c['po']}, run of {c['run']} copies. "
                 f"Each page was viewed on the proof monitor at workstation {c['ws']} and compared with the job instructions and the client's comments.")
    parts = [intro]
    for k, it in enumerate(items):
        v = key(f"tpl-{k}") % 3
        d = dict(id=it["item_id"], page=it["page"], el=it["element"], st=it["_stage_txt"],
                 pr=it["_prop_txt"], sh=it["shown_value"], rq=it["required_value"], fb=it["_fb_txt"])
        if v == 0:
            s = ("Line {id} is the {el} on page {page}, checked in the {st} pass. The monitor shows {pr} {sh}, "
                 "and the job instructions call for {rq}; reviewer feedback: {fb}.").format(**d)
        elif v == 1:
            s = ("{id}, page {page}, {el} (stage {st}): the {pr} on screen is {sh} while the ticket requires {rq}. "
                 "Client note: {fb}.").format(**d)
        else:
            s = ("On page {page} the {el} ({id}) was viewed in the {st} pass. The {pr} reads {sh} on the monitor "
                 "against a requirement of {rq}. Reviewer says {fb}.").format(**d)
        parts.append(s)
    parts.append("Changes get applied in the layout file and the page is re-checked on screen.")
    return " ".join(parts)


def packet_layout(title, items, c, key):
    ls = key("lab") % 2
    lines = []
    if key("tpos") % 2 == 0:
        lines.append(title)
        lines.append("JOB TICKET")
    else:
        lines.append("JOB TICKET")
        lines.append(f"Title: {title}")
    lines.append(f"Job no. {c['job']} | {c['pol']} {c['po']} | Run {c['run']} copies")
    lines.append("Output instructions per layout line (press-ready file, no other changes to the design):")
    for it in items:
        req_txt = (f"{it['_prop_txt']} must be {it['required_value']}" if ls == 0
                   else f"{it['_prop_txt']} spec {it['required_value']}")
        lines.append(f"{it['item_id']} | page {it['page']} | {it['element']} | {req_txt}")
    lines.append("")
    lines.append("---")
    lines.append(f"MONITOR CAPTURE LOG - workstation WS-{c['ws']}")
    for it in items:
        if ls == 0:
            lines.append(f"{it['item_id']} viewed at {it['_stage_txt']} (zoom {it['_zoom']}): {it['_prop_txt']} reads {it['shown_value']}")
        else:
            lines.append(f"{it['item_id']} | {it['_stage_txt']} | zoom {it['_zoom']} | {it['_prop_txt']} on screen: {it['shown_value']}")
    lines.append("")
    lines.append("---")
    lines.append("REVIEWER EMAIL")
    lines.append(f"Subject: notes on job {c['job']}")
    for it in items:
        if ls == 0:
            lines.append(f"{it['item_id']}: {it['_fb_txt']}")
        else:
            lines.append(f"Re {it['item_id']} - {it['_fb_txt']}")
    lines.append("Please update the file where the screen and the ticket disagree, then send the next pass.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build_row(a.seed, i), ensure_ascii=True))


if __name__ == "__main__":
    main()
