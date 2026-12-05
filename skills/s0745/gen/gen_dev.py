import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

STATUS_CUES = {
    "active": ["active", "in progress", "still open"],
    "delivered": ["delivered", "final approved", "closed out"],
    "cancelled": ["cancelled", "dropped", "killed"],
}
RIGHTS_CUES = {
    "cleared": ["cleared", "licensed for reuse", "studio-owned"],
    "restricted": ["restricted", "client-owned, no reuse", "license limited"],
}
STATUS_KEYS = ["active", "delivered", "cancelled"]
RIGHTS_KEYS = ["cleared", "restricted"]

FIRST = ["Harbor", "Lantern", "Copper", "Juniper", "Northgate", "Saffron", "Birchwood", "Tidewater", "Marlow", "Quarry", "Alder", "Pinecrest"]
SECOND = ["Row", "Lane", "Field", "Peak", "Supply", "Bay", "Mill", "Yard"]
THIRD = ["Studio", "Co", "Design", "Works", "Creative", "Graphics"]

STEMS = ["Spring_Flyer", "Dock_Photo", "Logo", "Client_Mark", "brochure_layout", "Team Portrait",
         "Banner_Ad", "Storefront", "Packaging_Mock", "Menu_Draft", "Event_Poster", "Headshot",
         "Catalog_Cover", "Icon_Set", "Annual_Report", "Trade_Show_Booth", "Lobby Shot",
         "notes", "moodboard", "Site_Visit", "Label_Art", "Truck_Wrap"]
TAGS = ["", "", "_{two}", "_v{one}", ".final.v{one}", " {one}", "_{two}", "-{two}"]
EXT_PHOTO = ["jpg", "jpeg", "heic", "cr2", "nef", "raw", "dng"]
EXT_IMAGE = ["png", "svg", "gif", "tif", "webp", "bmp"]
EXT_WORK = ["ai", "indd", "psd", "pdf", "fig", "sketch"]
EXT_OTHER = ["txt", "zip", "docx", "xlsx", "tar.gz"]
OWNERS = ["A. Moreno", "J. Okafor", "L. Brandt", "P. Nakamura", "S. Iyer", "T. Valdez"]

LAB = {
    "file": ["File", "File name", "Asset", "Filename"],
    "chk": ["Checksum", "Hash", "Chk", "Content code"],
    "mod": ["Last modified", "Modified", "Saved", "Mod. date"],
    "status": ["Project status", "Status", "Project"],
    "rights": ["Usage rights", "Rights", "License"],
    "size": ["Size", "Weight"],
    "owner": ["Designer", "Owner", "Saved by"],
}


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def k(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        return int(d[:12], 16) % m

    def pick(self, seq):
        return seq[self.k(len(seq))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.k(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def make_ext(r):
    grp = r.k(10)
    if grp < 3:
        e = r.pick(EXT_PHOTO)
    elif grp < 6:
        e = r.pick(EXT_IMAGE)
    elif grp < 9:
        e = r.pick(EXT_WORK)
    else:
        e = r.pick(EXT_OTHER)
    mode = r.k(5)
    if mode == 0:
        e = e.upper()
    elif mode == 1 and "." not in e:
        e = e.capitalize()
    return e


def make_checksum(r, used):
    while True:
        h = "%06x" % r.k(16 ** 6)
        h = h[:2] + r.pick("abcdf") + h[3:]
        if h not in used:
            used.add(h)
            return h


def make_date(r, pb, force_exact):
    if force_exact:
        return pb
    m = r.k(10)
    if m < 4:
        return pb - timedelta(days=1 + r.k(700))
    if m < 7:
        return pb + timedelta(days=1 + r.k(500))
    if m == 7:
        return pb
    if m == 8:
        return pb - timedelta(days=1)
    return pb + timedelta(days=1)


def gen_items(r, pb, count, n):
    items = []
    names = set()
    sums = set()
    exact_idx = count // 2 if n % 2 == 1 else -1
    for i in range(count):
        dup = i > 0 and r.k(100) < 25
        if dup:
            base = items[r.k(i)]
            stem, ext = base["file_name"].rsplit(".", 1) if base["file_name"].lower().endswith(".tar.gz") is False else (base["file_name"][:-7], "tar.gz")
            name = stem + r.pick(["_copy", " copy", "_final_copy", " (1)"]) + "." + ext
            if name.lower() in names:
                name = stem + f"_dup{i}." + ext
            names.add(name.lower())
            bd = date.fromisoformat(base["last_modified"])
            d = bd + timedelta(days=r.k(20))
            same = r.k(2) == 0
            st = base["project_status"] if same else r.pick(STATUS_KEYS)
            rt = base["usage_rights"] if same else r.pick(RIGHTS_KEYS)
            items.append({"file_name": name, "checksum": base["checksum"],
                          "last_modified": d.isoformat(), "project_status": st, "usage_rights": rt})
        else:
            stem = r.pick(STEMS)
            tag = r.pick(TAGS).replace("{two}", "%02d" % (1 + r.k(98))).replace("{one}", str(1 + r.k(4)))
            name = stem + tag + "." + make_ext(r)
            if name.lower() in names:
                name = stem + f"_{i + 10}" + name[len(stem):]
            names.add(name.lower())
            d = make_date(r, pb, i == exact_idx)
            items.append({"file_name": name, "checksum": make_checksum(r, sums),
                          "last_modified": d.isoformat(), "project_status": r.pick(STATUS_KEYS),
                          "usage_rights": r.pick(RIGHTS_KEYS)})
    return items


def layout_table(r, studio, pb, items, lab, cue_s, cue_r):
    cols = r.shuffle(["file", "chk", "mod", "status", "rights", "size", "owner"])
    commas = r.k(2) == 0
    if r.k(2) == 0:
        head = f"{studio} asset log, retention sweep. Purge before {pb}."
    else:
        head = f"Asset log for {studio}. Cutoff date for purging: {pb}."
    lines = [head, "", " | ".join(lab[c] for c in cols)]
    for it, (s, rt) in zip(items, zip(cue_s, cue_r)):
        kb = 40 + r.k(9000)
        size = f"{kb:,} KB" if commas else f"{kb} KB"
        vals = {"file": it["file_name"], "chk": it["checksum"], "mod": it["last_modified"],
                "status": s, "rights": rt, "size": size, "owner": r.pick(OWNERS)}
        lines.append(" | ".join(vals[c] for c in cols))
    lines.append("")
    lines.append(f"Export closed after {len(items)} rows. Rows that share a checksum hold the same content.")
    return "\n".join(lines)


def layout_prose(r, studio, pb, items, lab, cue_s, cue_r):
    if r.k(2) == 0:
        intro = f"{studio} is tidying its shared drive this week. The purge cutoff is {pb}, so please look at every file below."
    else:
        intro = f"Notes from the Monday sync at {studio}: we are cleaning the archive and the purge cutoff is {pb}. Here is what the drive export showed."
    sents = []
    for it, s, rt in zip(items, cue_s, cue_r):
        n_, c, d = it["file_name"], it["checksum"], it["last_modified"]
        t = r.k(4)
        if t == 0:
            x = f"{n_} has checksum {c} and was last modified {d}; the project is {s} and the file is marked {rt}."
        elif t == 1:
            x = f"On {d} someone last saved {n_} (hash {c}). Its project is {s}; rights: {rt}."
        elif t == 2:
            x = f"For {n_}: modified {d}, checksum {c}, status {s}, usage rights {rt}."
        else:
            x = f"The project behind {n_} is {s}. The file, checksum {c}, was last modified on {d}, and its reuse rights read {rt}."
        sents.append(x)
    paras = []
    i = 0
    while i < len(sents):
        step = 2 + r.k(2)
        paras.append(" ".join(sents[i:i + step]))
        i += step
    return intro + "\n\n" + "\n\n".join(paras) + "\n\nDesigners asked that nothing be deleted until the list is checked."


def layout_packet(r, studio, pb, items, lab, cue_s, cue_r):
    commas = r.k(2) == 0
    d1 = (f"DOC 1 - Cover note\nFrom: the production desk at {studio}.\n"
          f"Purge cutoff: files last modified before {pb} are candidates for clean-up. "
          f"The drive export, tracker and rights sheet follow.")
    rows = []
    for it in items:
        kb = 40 + r.k(9000)
        size = f"{kb:,} KB" if commas else f"{kb} KB"
        rows.append(f"{it['file_name']} | {lab['chk']} {it['checksum']} | {lab['mod']} {it['last_modified']} | {size}")
    d2 = "DOC 2 - Drive export\n" + "\n".join(rows)
    idx = list(range(len(items)))
    rot = r.k(len(items))
    idx3 = idx[rot:] + idx[:rot]
    d3 = "DOC 3 - Project tracker\n" + "\n".join(
        f"{items[i]['file_name']} - {lab['status'].lower()}: {cue_s[i]}" for i in idx3)
    idx4 = list(reversed(idx)) if r.k(2) == 0 else idx
    d4 = "DOC 4 - Rights sheet\n" + "\n".join(
        f"{items[i]['file_name']}: {lab['rights'].lower()} {cue_r[i]}" for i in idx4)
    return "\n\n".join([d1, d2, d3, d4])


def gen_case(seed, n):
    r = R(seed, n)
    studio = f"{r.pick(FIRST)} {r.pick(SECOND)} {r.pick(THIRD)}" if r.k(3) else f"{r.pick(FIRST)} {r.pick(THIRD)}"
    pb = date(2021, 1, 1) + timedelta(days=r.k(1000))
    count = 4 + r.k(6)
    items = gen_items(r, pb, count, n)
    lab = {key: r.pick(vals) for key, vals in LAB.items()}
    cue_s = [r.pick(STATUS_CUES[it["project_status"]]) for it in items]
    cue_r = [r.pick(RIGHTS_CUES[it["usage_rights"]]) for it in items]
    layout = (n + seed) % 3
    pbs = pb.isoformat()
    if layout == 0:
        text = layout_table(r, studio, pbs, items, lab, cue_s, cue_r)
    elif layout == 1:
        text = layout_prose(r, studio, pbs, items, lab, cue_s, cue_r)
    else:
        text = layout_packet(r, studio, pbs, items, lab, cue_s, cue_r)
    facts = {"studio": studio, "purge_before": pbs, "items": items}
    return text, facts


def norm(s):
    out = []
    for ch in s.lower():
        out.append(ch)
    return " ".join("".join(out).split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = gen_case(a.seed, n)
        bump = 0
        while norm(text) in seen:
            bump += 1
            text = text + "\n\nRevision " + str(bump)
        seen.add(norm(text))
        row = {"id": f"d-s{a.seed}-t745-{n:02d}", "sample_no": 745, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
