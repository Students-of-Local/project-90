import argparse
import hashlib
import json

CLIENTS = ["Harbor Supply Co", "Quillon Depot", "Marlow Dental", "Tern Bakery", "Fenwick Tools",
           "Alder Park Realty", "Cobalt Ridge Cafe", "Nimbus Travel", "Orchard Lane Books",
           "Sable Creek Outfitters", "Pinecrest Clinic", "Juniper Ward Florist", "Brisk Courier",
           "Lumen Yoga Studio", "Garnet Hill Winery", "Topaz Auto Parts"]
SUFFIXES = ["spring flyer", "annual report", "menu refresh", "catalog proof", "trade show booklet",
            "newsletter issue", "brochure refresh", "product sheet", "poster set", "holiday mailer",
            "season guide", "price update", "open house card", "service folder"]
FILES = ["cover_art", "flyer_layout", "logo", "banner_photo", "price_list", "badge", "team_photo",
         "menu_page", "map_inset", "back_cover", "product_shot", "icon_set", "header_graphic",
         "sidebar_ad", "floorplan", "chart_q3", "signature_block", "storefront", "hero_image",
         "coupon", "seal", "table_of_fees", "intro_page", "event_poster"]
FMT_CUE = {"indd": "InDesign", "docx": "Word", "psd": "Photoshop", "tif": "TIFF",
           "jpg": "JPEG", "png": "PNG", "ai": "Illustrator", "svg": "SVG"}
MODE_CUE = {"rgb": "RGB", "cmyk": "CMYK", "gray": "Grayscale"}
FORMATS = ["indd", "docx", "psd", "tif", "jpg", "png", "ai", "svg"]
DEST_CUES = {
    "print": {
        "for print": ["Deliverables are for print.", "Please prep everything for print."],
        "press-ready": ["Client wants everything press-ready.", "Deliver press-ready files by Friday."],
        "printed output": ["The job ends in printed output on the shop's press.", "Final destination is printed output."],
    },
    "web": {
        "for the Internet": ["Deliverables are for the Internet.", "Please prep everything for the Internet."],
        "web posting": ["Files go to the web posting queue on Monday.", "This ticket covers web posting of the files listed."],
        "online use": ["Client wants everything for online use.", "Final destination is online use."],
    },
}
NOTES = ["Client supplied all files by email.", "Please confirm proofs by Friday.",
         "Rush: customer is waiting on this one.", "Keep the original file names.",
         "Operator: shift B desk.", "Archive the originals when done."]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def next(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.next(len(lst))]


def whole_word_in(s, text):
    start = 0
    while True:
        i = text.find(s, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else " "
        j = i + len(s)
        after = text[j] if j < len(text) else " "
        ok_b = not (before.isalnum() or before == "_")
        ok_a = not (after.isalnum() or after == "_")
        if ok_b and ok_a:
            return True
        start = i + 1


def make_files(r, dest):
    cnt = 2 + r.next(5)
    idx = list(range(len(FILES)))
    chosen = []
    while len(chosen) < cnt:
        i = idx.pop(r.next(len(idx)))
        chosen.append(FILES[i])
    res_pool = {"print": [72, 96, 150, 200, 240, 300, 300, 300, 350, 600],
                "web": [72, 72, 96, 100, 150, 300, 300, 600]}[dest]
    out = []
    for name in chosen:
        fmt = r.pick(FORMATS)
        if fmt == "svg":
            mode = r.pick(["rgb", "rgb", "cmyk"])
        elif fmt == "ai":
            mode = r.pick(["cmyk", "rgb"])
        elif fmt == "docx":
            mode = r.pick(["rgb", "rgb", "gray"])
        elif fmt == "indd":
            mode = r.pick(["cmyk", "cmyk", "rgb"])
        else:
            mode = r.pick(["rgb", "cmyk", "gray", "rgb"])
        out.append({"file_name": name, "source_format": fmt, "color_mode": mode,
                    "resolution_ppi": r.pick(res_pool)})
    return out


def layout_table(r, files, intro, closing):
    cols = []
    cols.append((r.pick(["File", "Asset name", "Name"]), lambda f: f["file_name"]))
    cols.append((r.pick(["Format", "Type", "Current format"]), lambda f: FMT_CUE[f["source_format"]]))
    cols.append((r.pick(["Color", "Mode", "Color mode"]), lambda f: MODE_CUE[f["color_mode"]]))
    resstyle = r.next(2)
    reslabel = r.pick(["Res", "ppi", "Resolution"])
    cols.append((reslabel, (lambda f: str(f["resolution_ppi"]) + " ppi") if resstyle else (lambda f: str(f["resolution_ppi"]))))
    r2 = r.next(6)
    order = [[0, 1, 2, 3], [0, 3, 1, 2], [0, 2, 1, 3], [0, 1, 3, 2], [0, 3, 2, 1], [0, 2, 3, 1]][r2]
    cols = [cols[i] for i in order]
    extra = r.next(3)
    hdr = ["#"] + [c[0] for c in cols]
    if extra == 1:
        hdr.append("Size")
    elif extra == 2:
        hdr.append("Notes")
    lines = [" | ".join(hdr)]
    for i, f in enumerate(files):
        row = [str(i + 1)] + [c[1](f) for c in cols]
        if extra == 1:
            row.append(str(2 + r.next(40)) + " MB")
        elif extra == 2:
            row.append(r.pick(["client supplied", "final", "revised", "from archive"]))
        lines.append(" | ".join(row))
    return intro + "\n\n" + "\n".join(lines) + "\n\n" + closing


def layout_prose(r, files, intro, closing):
    sents = []
    for f in files:
        v = r.next(3)
        nm, fm, md, rs = f["file_name"], FMT_CUE[f["source_format"]], MODE_CUE[f["color_mode"]], f["resolution_ppi"]
        if v == 0:
            sents.append(f"{nm} is supplied as {fm}, {md}, {rs} ppi.")
        elif v == 1:
            sents.append(f"The {fm} file {nm} is {md} and runs {rs} pixels per inch.")
        else:
            sents.append(f"For {nm} we have {fm} art, color mode {md}, resolution {rs} ppi.")
    return intro + " The source files, in order: " + " ".join(sents) + " " + closing


def layout_packet(r, files, intro, closing, ticket):
    style = r.next(3)
    lines = []
    for f in files:
        nm, fm, md, rs = f["file_name"], FMT_CUE[f["source_format"]], MODE_CUE[f["color_mode"]], f["resolution_ppi"]
        if style == 0:
            lines.append(f"- {nm}: {fm}; {md}; {rs} ppi")
        elif style == 1:
            lines.append(f"{nm} ({fm}, {md}, {rs} ppi)")
        else:
            lines.append(f"file={nm} type={fm} mode={md} res={rs}")
    return (f"=== Work order {ticket} ===\n{intro}\n\n=== Asset list ===\n" + "\n".join(lines)
            + f"\n\n=== Shop note ===\n{closing}")


def build(seed, n):
    r = R(seed, n)
    dest = ["print", "web"][(n + seed) % 2]
    cue = r.pick(list(DEST_CUES[dest].keys()))
    dsent = r.pick(DEST_CUES[dest][cue])
    job = r.pick(CLIENTS) + " " + r.pick(SUFFIXES)
    files = make_files(r, dest)
    ticket = f"T-{3000 + seed * 100 + n * 7}"
    front = r.next(2) == 0
    if front:
        intro = f"{job}\nTicket {ticket}. {dsent}"
    else:
        intro = r.pick([f"Ticket {ticket}, job name: {job}. {dsent}",
                        f"Re: {job} (ticket {ticket}). {dsent}",
                        f"Please see the job called {job}, ticket {ticket}. {dsent}"])
    closing = r.pick(NOTES)
    lay = (n + seed) // 2 % 3 if False else r.next(3)
    if n % 3 == 0:
        lay = 0
    elif n % 3 == 1:
        lay = 1
    else:
        lay = 2
    if lay == 0:
        text = layout_table(r, files, intro, closing)
    elif lay == 1:
        text = layout_prose(r, files, intro, closing)
    else:
        text = layout_packet(r, files, intro, closing, ticket)
    facts = {"job_name": job, "destination": dest, "files": files}
    # self-check
    assert whole_word_in(job, text)
    assert cue in text
    for f in files:
        assert whole_word_in(f["file_name"], text)
        assert FMT_CUE[f["source_format"]] in text
        assert MODE_CUE[f["color_mode"]] in text
        assert whole_word_in(str(f["resolution_ppi"]), text)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text += " Ref " + str(k)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t1136-{n:02d}", "sample_no": 1136, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
