import argparse
import hashlib
import json

CUES = {
    "within": ["within tolerance", "at limit", "nominal"],
    "above": ["over limit", "above limit", "exceeds"],
    "below": ["under limit", "below limit", "short of"],
}

BASES = ["Harbor Two", "Cedar Ridge", "Summit Seven", "Marlow Bay", "Kestrel", "Lantern Hill",
         "Opal Coast", "Birchwood", "Foxglove", "Tidewater", "Granite Falls", "Willow Point",
         "Amber Delta", "Northgate", "Pinecrest", "Silver Quay", "Redfern", "Juniper Row",
         "Copper Lane", "Eastmoor", "Quarry Hill", "Saltmarsh", "Thistle", "Velvet Sound"]
SUFFIX = ["", "", " HD", " Plus", " North", " Simulcast", " East", " SD"]
OPS = ["M. Larkin", "T. Osei", "J. Varga", "P. Nandi", "S. Brandt", "A. Quill", "D. Reyes-Holt", "K. Moreau"]
FPS = ["29.97", "59.94", "23.98"]
PARAMS = ["fidelity", "brightness", "contrast"]

PLAIN = {"fidelity": "Fidelity", "brightness": "Brightness", "contrast": "Contrast"}
ALT = {"fidelity": "Signal fidelity", "brightness": "Luma brightness", "contrast": "Picture contrast"}
ABBR = {"fidelity": "FID", "brightness": "BRT", "contrast": "CON"}


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def verb3(cue, ref):
    return {
        "within tolerance": "sits within tolerance",
        "at limit": "sits at limit",
        "nominal": "is nominal",
        "over limit": "runs over limit",
        "above limit": "runs above limit",
        "exceeds": "exceeds " + ref,
        "under limit": "runs under limit",
        "below limit": "runs below limit",
        "short of": "falls short of " + ref,
    }[cue]


def make(seed, n):
    g = lambda t: H(seed, n, t)

    def pick(lst, t):
        return lst[g(t) % len(lst)]

    def shuf(lst, t):
        return sorted(lst, key=lambda x: g(t + "|" + str(x)))

    tx = pick(["TX", "VT", "BX", "LV", "PGM"], "txp") + "-" + str(1000 + g("txn") % 9000)
    channel = pick(BASES, "ch") + pick(SUFFIX, "sf")
    op = pick(OPS, "op")
    con = "VC-" + str(2 + g("con") % 30)
    tk = "WT-" + str(300 + g("tk") % 600)
    fr = pick(FPS, "fps")
    date = "2024-%02d-%02d" % (1 + g("mo") % 12, 1 + g("dy") % 28)
    time = "%02d:%02d" % (8 + g("hr") % 12, g("mi") % 60)
    comma = g("comma") % 2 == 0
    nits = g("nits") % 4 == 0

    # statuses
    if n % 5 == 0:
        st = {p: "within" for p in PARAMS}
    else:
        st = {p: ["within", "above", "below"][g("s" + p) % 3] for p in PARAMS}
        if all(v == "within" for v in st.values()):
            st["fidelity"] = ["above", "below"][g("force") % 2]
    cue = {p: pick(CUES[st[p]], "cue" + p) for p in PARAMS}

    def mk(t, flag):
        if flag and t % 10 == 0:
            return t // 10, str(t // 10)
        return t / 10, "%.1f" % (t / 10)

    def fmtint(v):
        return "{:,}".format(v) if comma else str(v)

    data = {}
    for p in PARAMS:
        if p == "brightness" and nits:
            lim = 800 + 50 * (g("bl") % 17)
            d = [10, 20, 50, 100, 150][g("bd") % 5]
            rd = lim if st[p] == "within" else (lim + d if st[p] == "above" else lim - d)
            data[p] = dict(lv=lim, rv=rd, lt=fmtint(lim), rt=fmtint(rd), unit="nits")
        else:
            lo, hi = {"fidelity": (800, 940), "brightness": (600, 1000), "contrast": (300, 700)}[p]
            t = lo + g("l" + p) % (hi - lo + 1)
            if g("ai" + p) % 2 == 0:
                t = (t // 10) * 10
            d = [1, 2, 5, 10, 20, 30, 60][g("d" + p) % 7]
            tr = t if st[p] == "within" else (t + d if st[p] == "above" else t - d)
            lflag = g("li" + p) % 2 == 0
            rflag = lflag if st[p] == "within" else (g("ri" + p) % 2 == 0)
            lv, lt = mk(t, lflag)
            rv, rt = mk(tr, rflag)
            unit = {"fidelity": "score", "brightness": "IRE", "contrast": "pts"}[p]
            data[p] = dict(lv=lv, rv=rv, lt=lt, rt=rt, unit=unit)

    ns = g("ns") % 3
    layout = (n + seed) % 3

    def nm(p, prose=False):
        if ns == 1:
            return ALT[p]
        if ns == 2 and not prose:
            return ABBR[p]
        return PLAIN[p]

    rl = pick(["reading", "measured level", "actual reading", "rdg"], "rl")
    ll = pick(["limit", "maximum", "ceiling", "cap", "configured limit"], "ll")
    ref = "the " + ll

    if layout == 0:
        cols = shuf(["Reading", "Limit", "Unit", "Flag"], "cols")
        flag_lab = pick(["Status", "Check", "Flag"], "fl")
        lab = {"Reading": rl.title(), "Limit": ll.title(), "Unit": "Unit", "Flag": flag_lab}
        header = " | ".join(["Parameter"] + [lab[c] for c in cols])
        rows = []
        for p in shuf(PARAMS, "ro") if g("ro2") % 2 == 0 else PARAMS:
            cell = {"Reading": data[p]["rt"], "Limit": data[p]["lt"], "Unit": data[p]["unit"], "Flag": cue[p]}
            rows.append(" | ".join([nm(p)] + [cell[c] for c in cols]))
        pre = [
            f"{tx} {channel} video console readout\nCaptured {date} {time} on console {con}, operator {op}.",
            f"VIDEO CONSOLE READOUT LOG\nChannel: {channel}   Transmission: {tx}\nConsole {con}; {date} {time}; operator {op}",
            f"Pre-air check, console {con}, {date}. Operator {op} pulled the following readout for {channel}, transmission {tx}:",
            f"{channel} / {tx}\nReadout captured {time} on {date} ({con}).",
        ][g("pre") % 4]
        foot = [
            f"Frame rate {fr} fps; scope graticule 0-100. Logged by {op}.",
            "Trim pots left at detent pending review.",
            f"Scope graticule 0-100, frame rate {fr} fps.",
        ][g("ft") % 3]
        text = pre + "\n\n" + header + "\n" + "\n".join(rows) + "\n\n" + foot
    elif layout == 1:
        sents = []
        for p in shuf(PARAMS, "po"):
            d = data[p]
            v3 = verb3(cue[p], ref)
            if g("t" + p) % 2 == 0:
                nme = nm(p, True)
                s = f"{nme} read {d['rt']} {d['unit']} against a {ll} of {d['lt']} and {v3}."
            else:
                nme = nm(p, True)
                nl = nme if nme[:1].isupper() and nme.split()[0] in ("FID", "BRT", "CON") else nme[0].lower() + nme[1:]
                s = f"For {nl}, the {rl} was {d['rt']} {d['unit']} while the {ll} was {d['lt']}; it {v3}."
            sents.append(s)
        intro = [
            f"{tx} on {channel} went through its pre-air check at {time} on console {con}.",
            f"{channel} was checked on console {con} at {time} on {date} for transmission {tx}.",
            f"Operator {op} ran {tx} for {channel} through console {con} on {date}.",
            f"Check notes, {date}: console {con}, {channel}, transmission {tx}.",
        ][g("in") % 4]
        outro = [
            f"Frame rate was {fr} fps and {op} logged the pass.",
            f"{op} logged the pass at {time}.",
            "Trim pots were left alone during the check.",
        ][g("out") % 3]
        text = intro + " " + " ".join(sents) + " " + outro
    else:
        order = shuf(PARAMS, "pk")
        if g("d1") % 2 == 0:
            d1 = f"WORK TICKET {tk}\nRequested by: {op}\nSubject: pre-air video check, {tx}\nChannel: {channel}\nBooked {date}, console {con}."
        else:
            d1 = f"{channel} - ticket {tk}\nPre-air video check for {tx}, requested by {op}.\nBooked {date}, console {con}."
        rd = "; ".join(f"{nm(p)} {data[p]['rt']} {data[p]['unit']}" for p in order)
        d2 = f"CONSOLE READOUT {time}\nScope readings at {time} ({fr} fps): {rd}."
        lm = "; ".join(f"{nm(p)} {ll} {data[p]['lt']} {data[p]['unit']}" for p in order)
        d3 = f"PRESET SHEET P-{10 + g('pp') % 80}\nLimits loaded on the console preset: {lm}. Trim range 0-100."
        qc = "; ".join(f"{nm(p)} {verb3(cue[p], ref)}" for p in order)
        d4 = f"QC NOTE ({op})\nOn the scope, {qc}. No further remarks."
        rest = shuf([d2, d3, d4], "docs")
        docs = [d1] + rest if g("first") % 3 != 0 else rest + [d1]
        text = "\n\n".join(docs)

    facts = {
        "transmission_id": tx,
        "channel": channel,
        "parameters": {
            p: {"reading": data[p]["rv"], "limit": data[p]["lv"], "status": st[p]} for p in PARAMS
        },
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make(a.seed, n)
        row = {"id": f"d-s{a.seed}-t723-{n:02d}", "sample_no": 723, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
