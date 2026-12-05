import argparse
import hashlib
import json
import sys

PLACES = ["Vesper Bay", "Marlow Point", "Tern Island", "Alder Ridge", "Cobble Harbor", "Quill Creek",
          "Saffron Valley", "Dunmore Heights", "Larkspur Run", "Ostrel Falls", "Pinewick", "Harrow Glen",
          "Brindle Cove", "Kestrel Flats", "Mossgate", "Yarrow Bend", "Thistledown", "Wren Landing",
          "Copperfield", "Ashby Crossing", "Fennimore", "Galloway Sound", "Lumen Park", "Redwater"]
SHOWS = ["Morning Show", "Evening News", "Traffic Cam", "Weather Desk", "Sports Roundup", "Late Bulletin",
         "Harbor Cam", "Community Hour", "Market Watch", "Studio Feed", "Skyline Cam", "Noon Report",
         "Council Live", "Farm Report", "Night Desk", "Press Briefing"]
NOTES = ["picture slightly soft", "no operator complaints", "monitor 3 flagged it", "clean after preset recall",
         "viewer email about colour", "shading looked fine on the preview", "lens swapped earlier",
         "nothing unusual", "waveform jittery at start", "tape playout source"]
OPS = ["R.T.", "M.K.", "J.O.", "S.V.", "D.L.", "A.N."]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def between(self, a, b):
        return a + self.int(b - a + 1)

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def level(r, kind):
    rng = {
        "b": ((70, 80), 75, (-20, 69), (81, 160)),
        "w": ((975, 1000), 1000, (860, 974), (1001, 1100)),
        "c": ((950, 1050), 1000, (700, 949), (1051, 1300)),
    }[kind]
    p = r.int(100)
    if p < 35:
        a, b = rng[0]
        return r.between(a, b)
    if p < 50:
        return rng[1]
    if p < 70:
        a, b = rng[2]
        return r.between(a, b)
    a, b = rng[3]
    return r.between(a, b)


def fmt(v, whole_ok):
    if whole_ok and v % 10 == 0:
        return str(v // 10)
    return f"{v / 10:.1f}"


def make_names(r, count):
    places = r.shuffle(PLACES)[:count]
    names = []
    for pl in places:
        show = r.pick(SHOWS)
        nm = f"{pl} {show}"
        if r.int(3) == 0:
            nm += " " + str(r.between(1, 9))
        names.append(nm)
    return names


def tc(r):
    return f"{r.between(5, 23):02d}:{r.pick(['00', '15', '30', '45'])}:00"


def layout_table(r, feeds, whole):
    nameh = r.pick(["Feed", "Source", "Transmission feed", "Program"])
    cols = [
        (r.pick(["Black (IRE)", "Pedestal IRE", "Blk lvl", "Black level IRE"]), "b"),
        (r.pick(["Peak white (IRE)", "White level IRE", "Wht pk", "White clip IRE"]), "w"),
        (r.pick(["Chroma", "Sat", "Chroma level", "Chroma (ref 100)"]), "c"),
    ]
    extras = r.shuffle([("Audio dBFS", "a"), ("TC", "t"), ("Preset", "p"), ("Operator note", "n")])[:r.between(2, 3)]
    allc = r.shuffle(cols + extras)
    if r.int(4) != 0:
        allc = [(nameh, "name")] + allc
    else:
        pos = r.between(1, len(allc))
        allc = allc[:pos] + [(nameh, "name")] + allc[pos:]
    lines = [f"Console QC sheet, Studio {r.pick(['A', 'B', 'C', 'D'])}, checked by {r.pick(OPS)}"]
    lines.append(" | ".join(h for h, _ in allc))
    for f in feeds:
        cells = []
        for _, k in allc:
            if k == "name":
                cells.append(f["feed_name"])
            elif k == "b":
                cells.append(fmt(f["_b"], whole))
            elif k == "w":
                cells.append(fmt(f["_w"], whole))
            elif k == "c":
                cells.append(fmt(f["_c"], whole))
            elif k == "a":
                cells.append(str(-r.between(10, 30)))
            elif k == "t":
                cells.append(tc(r))
            elif k == "p":
                cells.append("Preset " + r.pick(["NEWS-A", "SPORT-2", "LIVE-1", "CAM-B", "VT-3"]))
            else:
                cells.append(r.pick(NOTES))
        lines.append(" | ".join(cells))
    lines.append("Readings taken from the waveform monitor and vectorscope before air.")
    return "\n".join(lines)


def phrases(r, f, whole):
    b, w, c = fmt(f["_b"], whole), fmt(f["_w"], whole), fmt(f["_c"], whole)
    bl = r.pick([f"black level {b} IRE", f"a pedestal of {b} IRE", f"blacks sitting at {b} IRE", f"black {b}"])
    wl = r.pick([f"peak white {w} IRE", f"white level of {w} IRE", f"whites peaking at {w} IRE", f"white {w}"])
    cl = r.pick([f"chroma {c}", f"saturation reading {c}", f"chroma level {c}", f"colour saturation at {c}"])
    return bl, wl, cl


def layout_prose(r, feeds, whole):
    parts = []
    start_name = r.int(2) == 0
    for i, f in enumerate(feeds):
        bl, wl, cl = phrases(r, f, whole)
        nm = f["feed_name"]
        t = tc(r)
        a = -r.between(10, 30)
        note = r.pick(NOTES)
        order = r.int(3)
        if order == 0:
            body = f"{bl}, {wl} and {cl}"
        elif order == 1:
            body = f"{wl}, {bl} and {cl}"
        else:
            body = f"{cl}, {bl} and {wl}"
        if i == 0 and start_name:
            s = f"{nm} came up on the console at {t} with {body}; audio sat at {a} dBFS and {note}."
        elif i % 2 == 0:
            s = f"At {t} the operator logged {nm} with {body}, audio {a} dBFS, {note}."
        else:
            s = f"Next, on {nm} the waveform monitor gave {body} (timecode {t}); {note}."
        parts.append(s)
    intro = "" if start_name else r.pick(["Pre-air video check from the control room. ",
                                         "Notes from the console during the shift handover. ",
                                         "Quick QC rundown for the transmission desk. "])
    return intro + " ".join(parts) + " Please advise on the console control panel settings."


def layout_packet(r, feeds, whole):
    docs = []
    docs.append(f"MEMO 1\nFrom: {r.pick(OPS)} master control\nRe: waveform QC before the {r.pick(['morning', 'noon', 'evening', 'late'])} block, {len(feeds)} feed(s) checked.")
    for i, f in enumerate(feeds):
        bl, wl, cl = phrases(r, f, whole)
        a = -r.between(10, 30)
        docs.append(
            f"QC LOG ENTRY {i + 1}\nFeed:\n{f['feed_name']}\n"
            f"Reading at {tc(r)} shows {bl}, {wl} and {cl}. Audio {a} dBFS, "
            f"preset {r.pick(['NEWS-A', 'SPORT-2', 'LIVE-1', 'CAM-B', 'VT-3'])}, note: {r.pick(NOTES)}.")
    docs.append(f"MEMO {len(feeds) + 2}\nEngineer on duty {r.pick(OPS)} awaits the brightness, contrast and fidelity moves for the above.")
    return "\n\n".join(docs)


COUNTS = [1, 2, 3, 4, 2, 3, 1, 4, 2, 3]


def build(seed, n):
    r = R(seed, n)
    count = COUNTS[(n + seed * 3) % len(COUNTS)]
    names = make_names(r, count)
    feeds = []
    for nm in names:
        feeds.append({"feed_name": nm, "_b": level(r, "b"), "_w": level(r, "w"), "_c": level(r, "c")})
    whole = r.int(2) == 0
    lay = (n + seed) % 3
    if lay == 0:
        text = layout_table(r, feeds, whole)
    elif lay == 1:
        text = layout_prose(r, feeds, whole)
    else:
        text = layout_packet(r, feeds, whole)
    facts = {"feeds": [{"feed_name": f["feed_name"], "black_level": f["_b"] / 10,
                        "white_level": f["_w"] / 10, "chroma_level": f["_c"] / 10} for f in feeds]}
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
        extra = 0
        while key in seen:
            extra += 1
            text, facts = build(a.seed, n + 1000 * extra)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t723-{n:02d}", "sample_no": 723, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
