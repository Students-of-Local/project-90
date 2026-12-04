import argparse
import hashlib
import json


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], 'big') % k

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.u(len(pool))))
        return out


ADJ = ["Harbor", "Lantern", "Ember", "Tidal", "Copper", "Silent", "Glass", "Rowan", "Cinder", "Marble", "Willow", "Saffron"]
NOUN = ["Siege", "Market", "Relay", "Garden", "Foundry", "Caravan", "Lighthouse", "Arena", "Workshop", "Convoy", "Archive", "Bazaar"]
SUFFIX = ["Mode", "Update", "Overhaul", "Expansion", "System", "Rework", ""]
PLATS = ["PC", "Console A", "Console B", "Handheld", "Mobile", "VR Headset", "Cloud Stream"]
AREAS = ["performance", "networking", "save_data", "localization", "ui_flow", "gameplay_rules", "controls"]
IMPACTS = ["crash_or_data_loss", "blocks_progress", "gameplay_degraded", "cosmetic"]

CUES = {
    "area": {
        "performance": ["Performance", "load time", "frame rate"],
        "networking": ["Networking", "online", "matchmaking"],
        "save_data": ["Save data", "save file", "progress save"],
        "localization": ["Localization", "translation", "text fit"],
        "ui_flow": ["UI flow", "menu", "HUD"],
        "gameplay_rules": ["Gameplay rules", "combat", "economy"],
        "controls": ["Controls", "input", "controller mapping"],
    },
    "comparator": {
        "at_most": ["no more than", "at most", "must not exceed", "maximum"],
        "at_least": ["at least", "no less than", "minimum"],
        "exactly": ["exactly", "must equal"],
    },
    "impact": {
        "crash_or_data_loss": ["crash", "data loss", "corrupt"],
        "blocks_progress": ["cannot progress", "blocks progress", "soft lock"],
        "gameplay_degraded": ["gameplay is degraded", "degraded", "unfair play"],
        "cosmetic": ["cosmetic", "visual only", "minor polish"],
    },
    "certification": {
        "required": ["certification requirement", "cert required"],
        "not_required": ["no certification impact", "Cert: none"],
    },
    "status": {
        "approved": ["Approved", "signed off"],
        "draft": ["Draft", "design TBD"],
    },
}

PROFILES = {
    "performance": [("ms", ["at_most"], 500, 12000, 250), ("fps", ["at_least", "exactly"], 24, 120, 6),
                    ("seconds", ["at_most"], 2, 45, 1), ("megabytes", ["at_most"], 256, 4096, 128)],
    "networking": [("ms", ["at_most"], 40, 400, 10), ("players", ["at_most", "exactly", "at_least"], 2, 64, 1),
                   ("retries", ["at_most"], 0, 5, 1), ("seconds", ["at_most"], 5, 60, 5)],
    "save_data": [("slots", ["exactly", "at_most", "at_least"], 1, 12, 1), ("kilobytes", ["at_most"], 64, 8192, 64),
                  ("backups", ["at_least", "exactly"], 1, 5, 1), ("seconds", ["at_most"], 1, 10, 1)],
    "localization": [("characters", ["at_most"], 12, 1200, 4), ("lines", ["at_most"], 2, 6, 1),
                     ("languages", ["at_least", "exactly"], 4, 24, 1)],
    "ui_flow": [("taps", ["at_most"], 1, 6, 1), ("screens", ["at_most"], 2, 8, 1),
                ("seconds", ["at_most"], 1, 5, 1), ("tabs", ["exactly", "at_most"], 3, 12, 1)],
    "gameplay_rules": [("players", ["at_least", "at_most", "exactly"], 2, 16, 1), ("hits", ["exactly", "at_most"], 1, 10, 1),
                       ("coins", ["at_most", "at_least"], 100, 5000, 50), ("seconds", ["at_least", "at_most"], 5, 90, 5)],
    "controls": [("buttons", ["at_least", "exactly"], 2, 12, 1), ("bindings", ["at_most"], 4, 16, 1),
                 ("ms", ["at_most"], 16, 120, 2), ("presets", ["exactly"], 1, 5, 1)],
}

OWNERS = ["Core team", "Platform team", "Tools team", "Live team", "Design pod 2", "Systems pod", "Content team"]
NOTES = ["tuned after last playtest", "matches reference title", "revisit after beta", "agreed in design review",
         "tracked in ticket T{t}", "needs engine patch", "see wiki page {t}"]

ASKS = [
    "QA ask: please turn this spec into a test specification for the build: test type and priority for each requirement, the values that must pass and fail at the limit, platform coverage, number of cases and runs, manual or automated, and whether QA can start yet. Add build totals.",
    "Please send QA the test specification for every row above. We need to know which rows are ready and which have to wait, how many test runs that adds up to, and the pass and fail boundary for each limit.",
    "Handoff request from the design lead: QA needs a test specification covering each row, with test kind, urgency, boundary values, platforms to cover, case counts, runs, how it is executed, and start or wait. Thanks!",
]


def fmt_num(n, comma):
    return f"{n:,}" if (comma and n >= 1000) else str(n)


def plat_text(plats, style):
    if style == 0:
        return ", ".join(plats)
    if style == 1:
        return " / ".join(plats)
    if len(plats) == 1:
        return plats[0]
    return ", ".join(plats[:-1]) + " and " + plats[-1]


def make_date(r):
    return f"2024-{1 + r.u(12):02d}-{1 + r.u(28):02d}"


def build_facts(r, idx, N):
    adj = ADJ[idx % 12]
    noun = NOUN[(idx // 12 + idx) % 12]
    suffix = SUFFIX[r.u(len(SUFFIX))]
    feature = (adj + " " + noun + " " + suffix).strip()
    form = r.u(5)
    maj, mi, pa, k = r.u(3), 1 + r.u(12), r.u(30), 1 + r.u(4)
    num = 100 + r.u(900)
    if form == 0:
        build = f"{maj}.{mi}.{pa}-rc{k}"
    elif form == 1:
        build = f"{maj}.{mi}.{pa}-b{num}"
    elif form == 2:
        build = f"{maj}.{mi}.{pa}"
    elif form == 3:
        build = f"v{maj}.{mi}.{pa}"
    else:
        build = f"0.{mi}.{pa}-alpha{k}"
    pk = [1, 2, 2, 3, 3, 4, 2, 3, 1, 4][r.u(10)]
    plats = r.sample(PLATS, pk)
    count = 2 + r.u(5)
    areas = r.sample(AREAS, count)
    style = r.u(3)
    base = 1 + r.u(90)
    reqs = []
    ids = []
    kk = base
    for i in range(count):
        if style == 0:
            rid = f"REQ-{100 + kk}"
        elif style == 1:
            rid = f"{noun[:3].upper()}-{kk:02d}"
        else:
            rid = f"{noun[:4].upper()}-{kk}"
        kk += 1 + r.u(3)
        ids.append(rid)
    for i, area in enumerate(areas):
        unit, comps, lo, hi, step = r.pick(PROFILES[area])
        comp = r.pick(comps)
        thr = lo + step * r.u((hi - lo) // step + 1)
        impact = IMPACTS[r.u(4)]
        cert = "required" if r.u(5) < 2 else "not_required"
        status = "draft" if r.u(5) < 2 else "approved"
        reqs.append({"req_id": ids[i], "area": area, "comparator": comp, "threshold": thr, "unit": unit,
                     "impact": impact, "certification": cert, "status": status})
    return {"feature_name": feature, "build_version": build, "platforms": plats, "requirements": reqs}


def build_disp(r, f, comma):
    out = []
    for q in f["requirements"]:
        limit = f"{r.pick(CUES['comparator'][q['comparator']])} {fmt_num(q['threshold'], comma)} {q['unit']}"
        out.append({
            "id": q["req_id"],
            "area": r.pick(CUES["area"][q["area"]]),
            "limit": limit,
            "impact": r.pick(CUES["impact"][q["impact"]]),
            "cert": r.pick(CUES["certification"][q["certification"]]),
            "status": r.pick(CUES["status"][q["status"]]),
            "owner": r.pick(OWNERS),
            "edited": make_date(r),
            "note": r.pick(NOTES).replace("{t}", str(1000 + r.u(9000))),
        })
    return out


def render_table(r, f, d):
    feature, b = f["feature_name"], f["build_version"]
    pl = plat_text(f["platforms"], r.u(2))
    blab = r.pick(["Build", "Build ID", "Version", "Candidate build"])
    hv = r.u(3)
    day = make_date(r)
    if hv == 0:
        head = f"{feature} - design spec for QA handoff\n{blab}: {b}\nPlatforms: {pl}\n\n"
    elif hv == 1:
        head = f"DESIGN SPEC REVIEW\nFeature: {feature}\n{blab}: {b}\nTarget platforms (lead platform first): {pl}\n\n"
    else:
        head = f"Spec register export, {day}\nTitle: {feature}; {blab.lower()} {b}; platforms {pl}\n\n"
    cols = ["id", "area", "limit", "impact", "cert", "status"] + r.sample(["owner", "edited", "note"], 1 + r.u(2))
    order = r.sample(cols, len(cols))
    if r.u(4) > 0:
        order.remove("id")
        order.insert(0, "id")
    H = {
        "id": r.pick(["ID", "Req ID", "Requirement"]),
        "area": r.pick(["Area", "System"]),
        "limit": r.pick(["Limit", "Target", "Design value"]),
        "impact": r.pick(["If it fails", "Player impact", "Failure effect"]),
        "cert": r.pick(["Cert", "Certification"]),
        "status": r.pick(["Sign-off", "Status", "Design state"]),
        "owner": "Owner", "edited": "Edited", "note": "Note",
    }
    style = r.u(3)
    lines = []
    if style == 0:
        lines.append("| " + " | ".join(H[c] for c in order) + " |")
        lines.append("|" + "---|" * len(order))
        for x in d:
            lines.append("| " + " | ".join(x[c] if c != "edited" else x[c] for c in order) + " |")
    elif style == 1:
        lines.append(" | ".join(H[c] for c in order))
        for x in d:
            lines.append(" | ".join(x[c] for c in order))
    else:
        for i, x in enumerate(d):
            lines.append(f"Row {i + 1}: " + "; ".join(f"{H[c]}: {x[c]}" for c in order))
    return head + "\n".join(lines) + "\n\n" + r.pick(ASKS)


def render_prose(r, f, d):
    feature, b = f["feature_name"], f["build_version"]
    pl = plat_text(f["platforms"], 2)
    iv = r.u(3)
    if iv == 0:
        intro = f"{feature} is the next feature heading into QA, tagged {b} and aimed at {pl}. The designers want a test specification written from the rows below."
    elif iv == 1:
        intro = f"Notes for QA planning: the {feature} spec, tagged {b}, targets {pl}. The lead platform is the first one named."
    else:
        intro = f"Hi QA team, the design spec for {feature} is ready for you. Build {b} is the one under test, covering {pl}; the first one named is the lead platform."
    v = r.u(3)
    paras = []
    for x in d:
        if v == 0:
            p = (f"{x['id']} sits under {x['area']}. The limit is {x['limit']}. Failure effect: {x['impact']}. "
                 f"Platform holder note: {x['cert']}. Row state: {x['status']}.")
        elif v == 1:
            p = (f"Under {x['area']} we have {x['id']}: the design says {x['limit']} "
                 f"(impact if broken: {x['impact']}; {x['cert']}; marked {x['status']}). Owner is the {x['owner']}.")
        else:
            p = (f"Requirement {x['id']} ({x['area']}) - {x['limit']}. What the player sees on failure: {x['impact']}. "
                 f"Certification: {x['cert']}. Design: {x['status']}. Last edited {x['edited']}.")
        paras.append(p)
    return intro + "\n\n" + "\n\n".join(paras) + "\n\n" + r.pick(ASKS)


def render_packet(r, f, d):
    feature, b = f["feature_name"], f["build_version"]
    pl = plat_text(f["platforms"], r.u(2))
    blab = r.pick(["Build", "Build ID", "Version"])
    msg = (f"--- Message from QA lead ---\nSubject: {feature} / {blab} {b} - test spec needed\n"
           f"Hi, we are lining up the next test pass and need paperwork for this feature. " + r.pick(ASKS) + "\n")
    spec = [f"--- Design spec: {feature} ---", f"{blab}: {b}", f"Target platforms: {pl}", "ID | Area | Limit | Owner | Edited"]
    for x in d:
        spec.append(f"{x['id']} | {x['area']} | {x['limit']} | {x['owner']} | {x['edited']}")
    spec_s = "\n".join(spec) + "\n"
    imp = ["--- Player impact review ---"]
    for x in r.sample(d, len(d)):
        imp.append(f"{x['id']}: {x['impact']} ({x['note']})")
    cert = ["--- Platform cert tracker ---"]
    for x in r.sample(d, len(d)):
        cert.append(f"{x['id']} -> {x['cert']}")
    sig = ["--- Sign-off log ---"]
    for x in r.sample(d, len(d)):
        sig.append(f"{x['id']}: {x['status']}, logged {x['edited']}")
    secs = [spec_s, "\n".join(imp) + "\n", "\n".join(cert) + "\n", "\n".join(sig) + "\n"]
    if r.u(2):
        secs = [msg] + secs
    else:
        secs = secs + [msg]
    out = "\n".join(secs)
    if r.u(2):
        out = f"{feature}: QA handoff packet, {len(secs)} documents\n\n" + out
    return out


def gen_row(seed, n, N):
    r = Rng(seed, n)
    f = build_facts(r, seed * N + n, N)
    comma = r.u(2) == 1
    d = build_disp(r, f, comma)
    layout = (n + seed) % 3
    if layout == 0:
        text = render_table(r, f, d)
    elif layout == 1:
        text = render_prose(r, f, d)
    else:
        text = render_packet(r, f, d)
    return {"id": f"d-s{seed}-t317-{n:02d}", "sample_no": 317, "input": text, "facts": f}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(gen_row(a.seed, n, a.per_task)))


if __name__ == "__main__":
    main()
