import argparse
import hashlib
import json

ORGS = ["Harbor Supply Co", "Quillon Depot", "Maple Row Bakery", "Tessel Foods", "Norwick Tools", "Ardent Bank",
        "Pellam Clinic", "Orchid Lane Florist", "Veltro Motors", "Brindle Hardware", "Sable Creek Farm",
        "Corvin Books", "Lumen Optics", "Fenwick Dairy", "Daro Textiles", "Kestrel Travel", "Mirabel Salon",
        "Oakhaven Realty", "Plover Cafe", "Rushmoor Gym", "Tamsin Gifts", "Wexley Credit Union",
        "Yarrow Pharmacy", "Zephyr Cycles"]
TYPES = ["notice", "schedule", "headline", "price list", "coupon", "caption", "menu", "footer", "sidebar",
         "masthead", "disclaimer", "ad copy"]
CH = [-4, -3, -2.5, -2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2, 2.5, 3, 4, 6, 0]
POS = ["top", "middle", "bottom"]
CUES = {
    "top": ["placed at top", "top of page"],
    "middle": ["placed in middle", "center of page"],
    "bottom": ["placed at bottom", "bottom of page"],
}
STATUS = ["approved", "pending", "queued", "awaiting proof", "checked"]


def pick(seed, n, k, m):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(d, 16) % m


def fmt(x):
    if float(x) == int(x):
        return str(int(x))
    return repr(float(x))


def jnum(x):
    if float(x) == int(x):
        return int(x)
    return float(x)


def build(seed, i):
    g = lambda k, m: pick(seed, i, k, m)
    nb = 2 + g(1, 4)
    o0 = g(2, 24)
    t0 = g(3, 12)
    kind = ["Page", "Page", "Page", "Page", "Folio", "Plate"][g(4, 6)]
    page = f"{kind} {1 + g(5, 48)}"
    blocks = []
    for j in range(nb):
        name = ORGS[(o0 + j * 5) % 24] + " " + TYPES[(t0 + j * 7) % 12]
        s = 6 + g(10 + j * 5, 31)
        s = s + 0.5 if g(11 + j * 5, 4) == 0 else s
        c = CH[g(12 + j * 5, len(CH))]
        pos = POS[g(13 + j * 5, 3)]
        cue = CUES[pos][g(14 + j * 5, 2)]
        blocks.append({"name": name, "s": s, "c": c, "pos": pos, "cue": cue})
    job = 3000 + seed * 1000 + i * 37 + g(6, 30)
    copies = 1000 + g(7, 90) * 250
    cs = f"{copies:,}" if g(8, 2) == 0 else str(copies)
    layout = (i + seed) % 3
    status = [STATUS[g(40 + j, 5)] for j in range(nb)]
    if layout == 0:
        text = table(g, page, blocks, job, cs, status)
    elif layout == 1:
        text = prose(g, page, blocks, job, cs)
    else:
        text = packet(g, page, blocks, job, cs)
    facts = {
        "page_label": page,
        "blocks": [{"name": b["name"], "start_size_pt": jnum(b["s"]), "change_pt": jnum(b["c"]),
                    "position": b["pos"]} for b in blocks],
    }
    return text, facts


def table(g, page, blocks, job, cs, status):
    nm = ["Text block", "Block", "Item"][g(20, 3)]
    st = ["Start pt", "Current size (pt)", "Size pt"][g(21, 3)]
    ch = ["Change pt", "Adjust (pt)", "Resize (pt)"][g(22, 3)]
    ps = ["Placement", "Position"][g(23, 2)]
    orders = [["seq", "nm", "st", "ch", "ps", "status"],
              ["seq", "nm", "ps", "st", "ch", "status"],
              ["nm", "st", "ch", "ps", "status"]]
    order = orders[g(24, 3)]
    heads = {"seq": "Ln", "nm": nm, "st": st, "ch": ch, "ps": ps, "status": "Proof"}
    title = [f"PREPRESS JOB SHEET | job JT-{job} | {page} | run {cs} copies",
             f"{page} - make-up sheet, ticket JT-{job}, press run {cs}",
             f"Layout work record for {page} (ticket JT-{job}); quantity {cs}"][g(25, 3)]
    lines = [title, " | ".join(heads[c] for c in order)]
    for j, b in enumerate(blocks):
        vals = {"seq": f"L{j + 1}", "nm": b["name"], "st": fmt(b["s"]), "ch": fmt(b["c"]),
                "ps": b["cue"], "status": status[j]}
        lines.append(" | ".join(vals[c] for c in order))
    lines.append(["Operator note: apply changes in the layout file, then re-flow.",
                  "Note: keep margins as set up; output to plate after sign-off."][g(26, 2)])
    return "\n".join(lines)


TEMPL = [
    "{n} is currently {s} {u} and the client asked for a size change of {c} {u} ({cue}).",
    "For {n}: start at {s} {u}, change {c} {u}, {cue}.",
    "{n} starts at {s} {u}; adjust by {c} {u}; layout note: {cue}.",
    "The {n} block sits at {s} {u} now, requested change {c} {u}, layout: {cue}.",
]


def sentence(g, j, b, u, first):
    t = g(30 + j, 4)
    if first and t == 3:
        t = 0
    return TEMPL[t].format(n=b["name"], s=fmt(b["s"]), c=fmt(b["c"]), u=u, cue=b["cue"])


def prose(g, page, blocks, job, cs):
    u = ["pt", "points"][g(27, 2)]
    name_first = g(28, 2) == 0
    sents = [sentence(g, j, b, u, name_first and j == 0) for j, b in enumerate(blocks)]
    body = " ".join(sents)
    if name_first:
        return body + f" That covers {page} on job JT-{job}, which runs {cs} copies."
    intro = [f"Hi, the client sent edits for {page} on job JT-{job} (run of {cs} copies). ",
             f"Notes from the proof review of {page}, ticket JT-{job}, {cs} copies to print: ",
             f"Please make up {page} for job JT-{job} as follows. The run is {cs} copies. "][g(29, 3)]
    return intro + body + " Re-flow the text after the changes."


def packet(g, page, blocks, job, cs):
    parts = [f"--- Cover memo, job JT-{job} ---\nThis packet covers {page} of the brochure. The press run is {cs} copies, "
             f"so please finish the make-up today."]
    for j, b in enumerate(blocks):
        v = g(35 + j, 2)
        if v == 0:
            body = (f"For the {b['name']} block the client wants a size change of {fmt(b['c'])} pt from the "
                    f"current {fmt(b['s'])} pt. Layout: {b['cue']}. Please confirm by Friday.")
        else:
            body = (f"Re {b['name']}: it was set in {fmt(b['s'])} pt type. Requested change {fmt(b['c'])} pt. "
                    f"Keep it {b['cue']} and send a proof to the desk.")
        parts.append(f"--- Change note CN-{job + j + 1} (client email) ---\n{body}")
    parts.append("--- Press room slip ---\nPlates go out after sign-off; no other edits are pending.")
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text = text + f" Ref {k}."
            key = " ".join(text.lower().split())
        seen.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t1374-{i:02d}", "sample_no": 1374, "input": text,
                          "facts": facts}))


if __name__ == "__main__":
    main()
