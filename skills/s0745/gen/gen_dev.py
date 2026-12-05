import argparse
import hashlib
import json
import datetime

KINDS = ["final artwork", "working draft", "photo", "duplicate copy"]
KIND_CUES = {
    "final artwork": ["final artwork", "delivered final"],
    "working draft": ["working draft", "WIP file"],
    "photo": ["photograph", "photo shoot image"],
    "duplicate copy": ["duplicate copy", "dupe"],
}
APPR_CUES = {
    "signed off": ["client signed off", "sign-off received"],
    "awaiting sign-off": ["awaiting sign-off", "sign-off pending"],
}
LIC_CUES = {
    "owned": ["owned in-house", "own work"],
    "licensed": ["stock license active", "license current"],
    "license expired": ["stock license expired", "license lapsed"],
}
CLIENTS = ["Harbor Supply Co", "Quillon Depot", "Marlow Bakery", "Tidewater Realty",
           "Juniper Lane Cafe", "Northgate Optics", "Brindle Fitness", "Copperfield Tea",
           "Larkspur Dental", "Ostrander Hardware", "Pinecrest Credit Union", "Velda Florist"]
FIN = ["Logo Final", "Brochure Cover Final", "Annual Report Cover", "Packaging Label Final",
       "Business Card Final", "Menu Final", "Van Wrap Final", "Letterhead Final"]
DRAFT = ["Banner v2", "Poster", "Flyer v3", "Site Mockup", "Brochure Layout", "Signage Concept v1",
         "Social Pack Final Review", "Menu Layout v4", "Postcard Draft"]
PHOTO = ["Dock Photo", "Team Portrait", "Storefront Shot", "Product Shoot", "Lobby Photo",
         "Kitchen Candid", "Warehouse Wide"]
DESIGNERS = ["Mara", "Teo", "Priya", "Len", "Sol", "Ines", "Kofi"]
NOTES = ["came over from the old NAS", "flagged by the account team", "found during the drive migration",
         "needed for the portfolio refresh", "pulled from the shared drive", "no comment from the client",
         "listed in last quarter's cleanup too"]
INTROS = [
    "Archive intake register for the studio clean-up. Please decide what happens to every file below: archive it (and into which folder), keep it active, delete it, or hold it for a rights review.",
    "Intake register from the shared drive migration. For each file, tell me whether to archive, keep active, delete or hold for rights review.",
    "Here is this week's archive intake register for the design studio.",
    "Studio archive intake, one row per file. Sort each file into an action and a folder, then give totals.",
]
CLOSERS = ["Totals to follow after review.", "Please give the counts for each action at the end.",
           "Questions go to the studio manager.", ""]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def rand(self, a, b):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        v = int.from_bytes(d[:8], "big")
        return a + v % (b - a + 1)

    def pick(self, lst):
        return lst[self.rand(0, len(lst) - 1)]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.rand(0, i)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def split_ext(name):
    i = name.rfind(".")
    return name[:i], name[i:]


def gen_files(r, n, cutoff):
    cnt = r.rand(4, 11)
    weighted = ["final artwork"] * 3 + ["working draft"] * 4 + ["photo"] * 3 + ["duplicate copy"] * 2
    kinds = r.shuffle(KINDS)
    while len(kinds) < cnt:
        kinds.append(r.pick(weighted))
    clients = [r.pick(CLIENTS), r.pick(CLIENTS)]
    used = set()
    files = []
    draft_names = []
    draft_count = 0
    for k in kinds:
        cl = r.pick(clients)
        if k == "final artwork":
            name = f"{cl} {r.pick(FIN)}{r.pick(['.ai', '.pdf', '.eps', '.svg'])}"
        elif k == "working draft":
            name = f"{cl} {r.pick(DRAFT)}{r.pick(['.psd', '.indd', '.ai', '.fig'])}"
        elif k == "photo":
            item = r.pick(PHOTO)
            if r.rand(0, 1) == 0:
                name = f"{item} {r.rand(1, 999):04d}{r.pick(['.jpg', '.png', '.cr2'])}"
            else:
                name = f"{item.lower().replace(' ', '_')}_{r.rand(1, 99):02d}.tif"
        else:
            sfx = r.pick([" copy", " - Copy", " (2)", " copy 2"])
            if draft_names:
                stem, ext = split_ext(r.pick(draft_names))
            else:
                stem, ext = f"{cl} {r.pick(DRAFT)}", r.pick([".psd", ".indd"])
            name = stem + sfx + ext
        while name.lower() in used:
            stem, ext = split_ext(name)
            name = f"{stem} {r.rand(2, 9)}{ext}"
        used.add(name.lower())
        if k == "working draft":
            draft_names.append(name)
        # date
        if k == "working draft":
            if draft_count == 0 and n % 2 == 0:
                off = 0
            elif draft_count == 0:
                off = -r.rand(2, 250)
            else:
                t = r.rand(0, 9)
                if t < 2:
                    off = 0
                elif t == 2:
                    off = -1
                elif t == 3:
                    off = 1
                elif t < 7:
                    off = -r.rand(2, 300)
                else:
                    off = r.rand(2, 200)
            draft_count += 1
        else:
            off = r.rand(-400, 300)
        date = (cutoff + datetime.timedelta(days=off)).isoformat()
        appr = r.pick(["signed off", "awaiting sign-off"])
        t = r.rand(0, 9)
        lic = "owned" if t < 5 else ("licensed" if t < 8 else "license expired")
        if k == "photo" and r.rand(0, 2) == 0:
            lic = r.pick(["licensed", "license expired"])
        files.append({"file_name": name, "kind": k, "last_modified": date,
                      "approval": appr, "license": lic})
    return files


def policy(r, cutoff, datefirst):
    c = cutoff.isoformat()
    if datefirst:
        return r.pick([
            f"{c} is the stale-draft cutoff: working drafts last modified before that day count as stale.",
            f"{c} is the cutoff date in our archive policy; any working draft saved earlier than that is stale.",
        ])
    return r.pick([
        f"Archive policy: working drafts last modified before {c} are stale.",
        f"Stale-draft cutoff: {c}. A working draft saved earlier than that date is stale.",
        f"Per the archive policy the stale-draft cutoff is {c}; working drafts with a last-modified date before it are stale.",
    ])


def cues_for(r, f):
    return (r.pick(KIND_CUES[f["kind"]]), r.pick(APPR_CUES[f["approval"]]),
            r.pick(LIC_CUES[f["license"]]))


def fmt_kb(r, kb, comma):
    return f"{kb:,}" if comma else str(kb)


def render_table(r, cutoff, files):
    sep = r.pick([" | ", " ; "])
    datefirst = r.rand(0, 2) == 0
    comma = r.rand(0, 1) == 0
    heads = {
        "file": r.pick(["File", "File name", "Asset"]),
        "kind": r.pick(["Type", "Kind", "Category"]),
        "mod": r.pick(["Last modified", "Modified", "Last saved"]),
        "appr": r.pick(["Client status", "Approval", "Sign-off status"]),
        "lic": r.pick(["Rights", "License", "Image rights"]),
        "job": r.pick(["Job", "Job no"]),
        "size": r.pick(["Size (KB)", "KB"]),
        "who": r.pick(["Designer", "Owner"]),
    }
    cols = ["kind", "mod", "appr", "lic"] + r.shuffle(["job", "size", "who"])[:r.rand(1, 2)]
    cols = r.shuffle(cols)
    if r.rand(0, 2) > 0:
        cols = ["file"] + cols
    else:
        cols = r.shuffle(["file"] + cols)
    lines = [sep.join(heads[c] for c in cols)]
    for f in files:
        kc, ac, lc = cues_for(r, f)
        vals = {
            "file": f["file_name"], "kind": kc, "mod": f["last_modified"], "appr": ac, "lic": lc,
            "job": f"JOB-{r.rand(1000, 9999)}",
            "size": fmt_kb(r, r.rand(80, 60000), comma),
            "who": r.pick(DESIGNERS),
        }
        lines.append(sep.join(vals[c] for c in cols))
    pol = policy(r, cutoff, datefirst)
    parts = []
    if datefirst:
        parts.append(pol)
        parts.append(r.pick(INTROS))
    else:
        parts.append(r.pick(INTROS))
        parts.append(pol)
    parts.append("\n".join(lines))
    cl = r.pick(CLOSERS)
    if cl:
        parts.append(cl)
    return "\n\n".join(parts)


def prose_sentence(r, f, first):
    kc, ac, lc = cues_for(r, f)
    nm, d = f["file_name"], f["last_modified"]
    opts = [
        f"{nm} ({kc}) was last modified {d}. Status: {ac}. Rights: {lc}.",
        f"Next, {nm}: a {kc}, last modified {d}, {ac}, and the rights read {lc}.",
        f"{nm} is a {kc} last modified {d}; {ac}; rights: {lc}.",
        f"Then there is {nm}, a {kc} last modified {d}. On the client side it is {ac}, and the rights are {lc}.",
    ]
    if first:
        return r.pick([opts[0], opts[2]])
    return r.pick(opts)


def render_prose(r, cutoff, files):
    namefirst = r.rand(0, 1) == 0
    sents = []
    if namefirst:
        sents.append(prose_sentence(r, files[0], True))
        sents.append(policy(r, cutoff, False))
        for f in files[1:]:
            sents.append(prose_sentence(r, f, False))
    else:
        sents.append(r.pick(INTROS))
        sents.append(policy(r, cutoff, False))
        for f in files:
            sents.append(prose_sentence(r, f, False))
    cl = r.pick(CLOSERS)
    if cl:
        sents.append(cl)
    # break into paragraphs
    paras = []
    cur = []
    for s in sents:
        cur.append(s)
        if len(cur) >= r.rand(2, 4):
            paras.append(" ".join(cur))
            cur = []
    if cur:
        paras.append(" ".join(cur))
    return "\n\n".join(paras)


def render_packet(r, cutoff, files):
    docs = []
    docs.append("MEMO from the studio manager\n" + r.pick(INTROS) + " " + policy(r, cutoff, False))
    comma = r.rand(0, 1) == 0
    for i, f in enumerate(files):
        kc, ac, lc = cues_for(r, f)
        nm, d = f["file_name"], f["last_modified"]
        who = r.pick(DESIGNERS)
        kb = fmt_kb(r, r.rand(80, 60000), comma)
        if r.rand(0, 1) == 0:
            docs.append(
                f"From: {who}\nSubject: {nm}\n\nHi, passing this one along. It is a {kc}, "
                f"last modified {d}. Client side: {ac}. Rights: {lc}. About {kb} KB, {r.pick(NOTES)}.")
        else:
            docs.append(
                f"Slip {i + 1} (job {r.rand(1000, 9999)}, {who})\nFile: {nm} ({kb} KB)\n"
                f"Type {kc}; last modified {d}\nClient status: {ac}; rights: {lc}\nNote: {r.pick(NOTES)}")
    cl = r.pick(CLOSERS)
    if cl:
        docs.append("Reminder: " + cl)
    return "\n---\n".join(docs)


def build(seed, n):
    r = R(seed, n)
    cutoff = datetime.date(2022, 1, 1) + datetime.timedelta(days=r.rand(0, 1400))
    files = gen_files(r, n, cutoff)
    lay = (seed + n) % 3
    if lay == 0:
        text = render_table(r, cutoff, files)
    elif lay == 1:
        text = render_prose(r, cutoff, files)
    else:
        text = render_packet(r, cutoff, files)
    facts = {"stale_before": cutoff.isoformat(), "files": files}
    return {"id": f"d-s{seed}-t745-{n:02d}", "sample_no": 745, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


main()
