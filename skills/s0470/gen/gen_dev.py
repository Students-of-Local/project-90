import argparse
import hashlib
import json

SAMPLE_NO = 470

ADJ = ["Harbor", "Cedar", "Nimbus", "Orchid", "Falcon", "Granite", "Willow", "Summit", "Copper", "Lumen", "Tundra", "Maple", "Quartz", "Beacon", "Juniper", "Atlas"]
NOUN = ["Logic", "Relay", "Driver", "Sensor", "Gateway", "Controller", "Amplifier", "Monitor", "Bridge", "Timer", "Regulator", "Probe", "Hub", "Decoder"]
REVS = ["", " Rev B", " Rev C", " rev 2", " (Rev D)", "", " Rev A"]
EXTS = [".gbr", ".art", ".pho", ".gbr"]
POOL = [
    ("Top Copper", "TOP"), ("Bottom Copper", "BOT"), ("Inner 1", "IN1"), ("Inner 2", "IN2"),
    ("Top Solder Mask", "SMT"), ("Bottom Solder Mask", "SMB"), ("Top Silkscreen", "SST"),
    ("Bottom Silkscreen", "SSB"), ("Top Paste", "PST"), ("Bottom Paste", "PSB"), ("Board Outline", "OUT"),
]
FILE_LABELS = ["Photo-plot file", "Output file", "Mask file", "Artwork file"]
AP_LABELS = ["Apertures", "Aperture count", "ADD defs", "Distinct apertures"]
FL_LABELS = ["Flashes", "D03 flashes", "Flash count", "D03 ops"]
PROSE = [
    "The {name} layer goes out as {file} with {ap} distinct apertures and {fl} flashes (D03).",
    "{file} carries {name}: {ap} apertures defined, {fl} D03 flashes.",
    "For {name}, the photo-plot file is {file}; the aperture list has {ap} entries and the layer flashes {fl} times.",
    "{name} ({file}) needs {ap} apertures and {fl} flash operations.",
]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def fmt(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, n):
    def g(tag, m):
        return h(seed, n, tag) % m

    board = ADJ[g("adj", len(ADJ))] + " " + NOUN[g("noun", len(NOUN))]
    rev = REVS[g("rev", len(REVS))]
    prefix = "".join(w[0] for w in board.split()) + "".join(w[1] for w in board.split()[:1]).upper()
    job = "J-" + str(1000 + g("job", 9000))
    ext = EXTS[g("ext", len(EXTS))]
    k = 2 + g("k", 5)
    idxs = sorted(range(len(POOL)), key=lambda i: h(seed, n, "pick%d" % i))[:k]
    idxs.sort()
    comma_mode = g("comma", 3)  # 0 plain, 1 comma, 2 mixed
    layers = []
    for j, i in enumerate(idxs):
        name, tag = POOL[i]
        fname = prefix + "_" + tag + ext
        ap = 3 + g("ap%d" % j, 38)
        big = g("big%d" % j, 4)
        if big == 0:
            fl = g("fl%d" % j, 12)
        elif big == 1:
            fl = 1000 + g("fl%d" % j, 3800)
        else:
            fl = 12 + g("fl%d" % j, 980)
        layers.append({"name": name, "mask_file": fname, "apertures": ap, "flashes": fl})

    def cm(j):
        if comma_mode == 0:
            return False
        if comma_mode == 1:
            return True
        return g("cm%d" % j, 2) == 1

    first = ((n // 3) + seed) % 2 == 0
    layout = (n + seed) % 3
    lines = []
    if layout == 0:
        if first:
            lines.append(f"{board}{rev} photoplot release sheet, job {job}")
        else:
            lines.append(f"PHOTOPLOT RELEASE SHEET - job {job}")
            lines.append(f"Board: {board}{rev}")
        lines.append("Units mm, format 4.6, RS-274X, film plot at 1 to 1 scale")
        delim = [" | ", "\t", " ; "][g("delim", 3)]
        file_l = FILE_LABELS[g("fl_l", 4)]
        ap_l = AP_LABELS[g("ap_l", 4)]
        fl_l = FL_LABELS[g("fll", 4)]
        cols = ["layer", "file", "pol", "ap", "fl", "feat"]
        cols.sort(key=lambda c: h(seed, n, "col" + c))
        heads = {"layer": "Layer", "file": file_l, "pol": "Polarity", "ap": ap_l, "fl": fl_l, "feat": "Min feature mm"}
        lines.append(delim.join(["Seq"] + [heads[c] for c in cols]))
        for j, L in enumerate(layers):
            pol = "negative" if "Mask" in L["name"] else "positive"
            vals = {
                "layer": L["name"], "file": L["mask_file"], "pol": pol,
                "ap": fmt(L["apertures"], cm(j)), "fl": fmt(L["flashes"], cm(j)),
                "feat": "0.%02d" % (5 + g("feat%d" % j, 20)),
            }
            lines.append(delim.join([str(j + 1)] + [vals[c] for c in cols]))
        lines.append("Tapes to be written after DRC sign-off; one film sheet per layer.")
    elif layout == 1:
        if first:
            intro = f"{board}{rev} is ready for tape-out under job {job}."
        else:
            intro = f"Tape-out request for job {job}: the board is {board}{rev}, final layout frozen."
        parts = [intro]
        for j, L in enumerate(layers):
            t = PROSE[g("t%d" % j, len(PROSE))]
            parts.append(t.format(name=L["name"], file=L["mask_file"], ap=fmt(L["apertures"], cm(j)), fl=fmt(L["flashes"], cm(j))))
        parts.append("Plot everything in RS-274X with metric units and send the film request to the plotter room.")
        lines.append(" ".join(parts))
    else:
        ap_l = ["apertures", "aperture_count", "ADD", "apt"][g("apl3", 4)]
        fl_l = ["flashes", "D03", "flash_count", "flashes_D03"][g("fll3", 4)]
        if first:
            a = [f"{board}{rev} - transmittal", "To: CAM / photoplot room", f"Re: final layout, job {job}", f"Layers released: {k}", "Please cut tapes for film."]
        else:
            a = ["TRANSMITTAL", "To: CAM / photoplot room", f"Re: {board}{rev} final layout, job {job}", f"Layers released: {k}", "Please cut tapes for film."]
        b = ["PLOT LOG"]
        for j, L in enumerate(layers):
            b.append(f"[{L['name']}] file={L['mask_file']} {ap_l}={fmt(L['apertures'], cm(j))} {fl_l}={fmt(L['flashes'], cm(j))}")
        c = ["CAM NOTES", "Gerber RS-274X, units mm, coordinate format 4.6.", "Min trace/space 0.10 mm; one film sheet per layer.", "%FSLAX46Y46*%"]
        docs = ["\n".join(a), "\n".join(b), "\n".join(c)]
        if not first:
            docs = [docs[2], docs[0], docs[1]]
        lines.append("\n---\n".join(docs))
    text = "\n".join(lines)
    return text, {"board_name": board, "layers": layers}


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        if norm(text) in seen:
            text = text + "\nTicket " + str(a.seed) + str(n)
        seen.add(norm(text))
        row = {"id": "d-s%d-t%d-%02d" % (a.seed, SAMPLE_NO, n), "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
