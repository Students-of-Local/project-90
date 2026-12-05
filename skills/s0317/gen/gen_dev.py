import argparse
import hashlib
import json
import sys

AREAS = ["combat", "multiplayer", "menus", "audio", "rendering"]
AREA_CUES = {
    "combat": ["combat", "weapons", "damage"],
    "multiplayer": ["multiplayer", "matchmaking", "online co-op"],
    "menus": ["menus", "UI", "HUD"],
    "audio": ["audio", "sound", "music"],
    "rendering": ["rendering", "graphics", "lighting"],
}
CHANGES = ["new", "modified", "bugfix"]
CHG_CUES = {
    "new": ["new feature", "brand new"],
    "modified": ["modified", "reworked", "tuned"],
    "bugfix": ["bugfix", "bug fix"],
}
CHG_PHRASE = {
    "new feature": "a new feature",
    "brand new": "brand new",
    "modified": "modified",
    "reworked": "reworked",
    "tuned": "tuned",
    "bugfix": "a bugfix",
    "bug fix": "a bug fix",
}
TITLES = {
    "combat": ["Ember lance charge", "Parry timing window", "Shield bash recoil", "Crossbow reload cadence", "Armor break threshold"],
    "multiplayer": ["Lobby party invites", "Ranked queue timer", "Host migration", "Squad ready check", "Region ping picker"],
    "menus": ["Settings page tabs", "Inventory grid sorting", "Pause screen layout", "Loadout picker", "Controller prompt glyphs"],
    "audio": ["Footstep mix", "Ambient cave loops", "Voice ducking", "Boss stinger cues", "Reverb zones"],
    "rendering": ["Shadow cascades", "Water reflections", "Fog volumes", "Foliage fade", "Bloom curve"],
}
FIRSTS = ["Priya", "Tomas", "Marguerite", "Dellan", "Ines", "Kofi", "Sunita", "Bram", "Yara", "Leif",
          "Odalys", "Henrik", "Mirela", "Jasper", "Noor", "Teodor", "Anwen", "Rafael", "Sabine", "Cormac"]
LASTS = ["Raman", "Aldric", "Voss", "Okafor", "Lindqvist", "Pereira", "Haddad", "Brennan", "Kowalczyk", "Mbeki",
         "Tanaka", "Ferreira", "Ostrow", "Delacroix", "Nakamura", "Whitlock", "Sandoval", "Iyer", "Bellamy", "Quill"]
STATUSES = ["ready", "in review", "staged", "merged"]
CLOSINGS = [
    "Questions go to the design channel.",
    "Platform targets are locked for this milestone.",
    "Crash counts come from the tracker snapshot taken this morning.",
    "Thanks, design team",
    "",
]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def nxt(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(d[:8], "big") % k

    def pick(self, lst):
        return lst[self.nxt(len(lst))]

    def chance(self, pct):
        return self.nxt(100) < pct

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.nxt(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def pl(k, sing, plur=None):
    if k == 1:
        return f"{k} {sing}"
    return f"{k} {plur if plur else sing + 's'}"


def make_label(r):
    kind = r.nxt(6)
    a = r.nxt(3)
    b = 1 + r.nxt(12)
    c = r.nxt(10)
    d = 1 + r.nxt(4)
    if kind == 0:
        return f"Build {a}.{b}.{c}-rc{d}"
    if kind == 1:
        return f"Nightly {1000 + r.nxt(9000)}"
    if kind == 2:
        return f"Build {a}.{b}.{c}"
    if kind == 3:
        return f"Alpha {a + 1}.{b + r.nxt(30)}"
    if kind == 4:
        return f"v{a}.{b}.{c}-beta{d}"
    return f"Candidate {100 + r.nxt(900)}"


def make_name(r):
    first = r.pick(FIRSTS)
    last = r.pick(LASTS)
    if r.chance(15):
        other = r.pick(LASTS)
        if other != last:
            last = last + "-" + other
    return f"{first} {last}"


def make_features(r, k):
    prefix = r.pick(["FT", "GD", "TKT", "DES", "GAME", "WB", "FEAT"])
    num = r.pick([100, 200, 1000, 40, 500]) + r.nxt(700)
    used_titles = set()
    feats = []
    for _ in range(k):
        num += 1 + r.nxt(19)
        area = r.pick(AREAS)
        change = r.pick(CHANGES)
        plat = 1 + r.nxt(6)
        v = r.nxt(100)
        if v < 55:
            crash = 0
        elif v < 80:
            crash = 1
        elif v < 92:
            crash = 2
        else:
            crash = 3 + r.nxt(3)
        title = None
        for _t in range(6):
            cand = r.pick(TITLES[area])
            if cand not in used_titles:
                title = cand
                break
        if title is None:
            title = TITLES[area][0] + " v2"
        used_titles.add(title)
        feats.append({
            "feature_id": f"{prefix}-{num}",
            "area": area,
            "change_type": change,
            "platform_count": plat,
            "open_crash_bugs": crash,
            "_ac": r.pick(AREA_CUES[area]),
            "_cc": r.pick(CHG_CUES[change]),
            "_title": title,
            "_closed": r.nxt(6),
            "_owner": "des-%02d" % (10 + r.nxt(80)),
            "_status": r.pick(STATUSES),
        })
    return feats


def intro(r, lead, label):
    s = r.nxt(5)
    if s == 0:
        return f"{lead}, the design team's handoff for {label} is below. Please plan test coverage from it."
    if s == 1:
        return f"{label} handoff to QA, addressed to {lead}, QA lead. Feature list follows."
    if s == 2:
        return f"To: {lead}\nFrom: Game Design\nSubject: {label} feature handoff"
    if s == 3:
        return (f"Hi {lead}, this is what is going into {label}, with platform targets and crash tracker "
                f"numbers per feature below.")
    return f"Handoff note for {label}\nQA contact: {lead}"


def render_table(r, head, feats, show_title, show_closed):
    hdr = {
        "id": r.pick(["Ticket", "ID", "Feature", "Feature ID"]),
        "title": r.pick(["Title", "Summary"]),
        "area": r.pick(["Area", "System", "Category"]),
        "chg": r.pick(["Change", "Change type", "Type"]),
        "plat": r.pick(["Platforms", "Target platforms", "Plats", "Platform count"]),
        "crash": r.pick(["Open crash bugs", "Open crashes", "Crash bugs open"]),
        "owner": r.pick(["Owner", "Design owner"]),
        "status": "Status",
        "closed": "Closed bugs",
    }
    cols = ["area", "chg", "plat", "crash"]
    if show_title:
        cols.append("title")
    if r.chance(40):
        cols.append("owner")
    if r.chance(40):
        cols.append("status")
    if show_closed:
        cols.append("closed")
    cols = r.shuffle(cols)
    if r.chance(75):
        cols.insert(0, "id")
    else:
        cols.insert(r.nxt(len(cols) + 1), "id")

    def cell(f, c):
        if c == "id":
            return f["feature_id"]
        if c == "title":
            return f["_title"]
        if c == "area":
            return f["_ac"]
        if c == "chg":
            return f["_cc"]
        if c == "plat":
            return str(f["platform_count"])
        if c == "crash":
            return str(f["open_crash_bugs"])
        if c == "owner":
            return f["_owner"]
        if c == "status":
            return f["_status"]
        return str(f["_closed"])

    rows = [[hdr[c] for c in cols]] + [[cell(f, c) for c in cols] for f in feats]
    style = r.nxt(3)
    lines = []
    if style == 0:
        for row in rows:
            lines.append("\t".join(row))
    else:
        widths = [max(len(row[i]) for row in rows) for i in range(len(cols))]
        sep = " | "
        for idx, row in enumerate(rows):
            padded = [row[i].ljust(widths[i]) for i in range(len(cols))]
            line = sep.join(padded).rstrip()
            if style == 2:
                line = "| " + sep.join(padded) + " |"
            lines.append(line)
            if idx == 0 and style == 2:
                lines.append("| " + " | ".join("-" * w for w in widths) + " |")
    notes = []
    if show_closed:
        notes.append("Only open crash bugs count toward the crash column; closed bugs are shown for context.")
    return head + "\n\n" + "\n".join(lines) + ("\n\n" + " ".join(notes) if notes else "")


PLAT_PIECES = [
    lambda p: f"has to run on {pl(p, 'platform')}",
    lambda p: f"targets {pl(p, 'platform')}",
    lambda p: f"ships to {pl(p, 'target platform')}",
    lambda p: f"covers {pl(p, 'plat')}",
]
CRASH_PIECES = [
    lambda c: f"carries {pl(c, 'open crash bug')}",
    lambda c: f"shows {pl(c, 'crash bug')} still open",
    lambda c: f"has {pl(c, 'open crash', 'open crashes')} in the tracker",
    lambda c: f"lists {pl(c, 'open crash bug')} on the tracker",
]


def render_prose(r, head, feats, show_title, show_closed):
    sents = []
    for i, f in enumerate(feats):
        t = f" ({f['_title']})" if show_title else ""
        area = f["_ac"]
        chg = CHG_PHRASE[f["_cc"]]
        plat = r.pick(PLAT_PIECES)(f["platform_count"])
        crash = r.pick(CRASH_PIECES)(f["open_crash_bugs"])
        extra = ""
        if show_closed:
            extra = f" (closed crash bugs: {f['_closed']}, not counted)"
        fid = f["feature_id"]
        tpl = 0 if i == 0 else r.nxt(3)
        if tpl == 0:
            s = f"{fid}{t} sits in the {area} area and is {chg}. It {plat} and {crash}{extra}."
        elif tpl == 1:
            s = f"In {area}, {fid}{t} is {chg}; it {plat}, and it {crash}{extra}."
        else:
            s = f"Also {fid}{t}: {area} area, {chg}. It {plat} and {crash}{extra}."
        sents.append(s)
    paras = []
    step = 1 + r.nxt(3)
    for i in range(0, len(sents), step):
        paras.append(" ".join(sents[i:i + step]))
    return head + "\n\n" + "\n\n".join(paras)


def render_packet(r, head, feats, show_title, show_closed):
    total = len(feats) + 2
    parts = [f"=== Document 1 of {total}: cover note ===\n{head}"]
    for i, f in enumerate(feats):
        fid = f["feature_id"]
        title = f["_title"]
        if r.chance(50):
            ttl = f" ({title})" if show_title else ""
            plat = r.pick(PLAT_PIECES)(f["platform_count"])
            crash = r.pick(CRASH_PIECES)(f["open_crash_bugs"])
            closed = f" Closed crash bugs, not counted: {f['_closed']}." if show_closed else ""
            body = (f"Ticket {fid}{ttl}\n"
                    f"Design note: the {f['_ac']} area; change is {CHG_PHRASE[f['_cc']]}. It {plat}. "
                    f"Tracker check: it {crash}.{closed}\n"
                    f"Owner {f['_owner']}, status {f['_status']}.")
        else:
            day = 1 + r.nxt(28)
            month = 1 + r.nxt(12)
            line = (f"[tracker] {fid} | {title} | owner {f['_owner']} | status {f['_status']} | "
                    f"updated 2024-{month:02d}-{day:02d} | area {f['_ac']} | change {f['_cc']} | "
                    f"platforms {f['platform_count']} | open crash bugs {f['open_crash_bugs']}")
            if show_closed:
                line += f" | closed bugs {f['_closed']}"
            body = line
        parts.append(f"=== Document {i + 2} of {total}: ticket record ===\n{body}")
    parts.append(f"=== Document {total} of {total}: QA intake ===\nSpecifications are requested for every ticket above, in the same order.")
    return "\n\n".join(parts)


KS = [3, 5, 2, 4, 6, 1, 7, 3, 4, 5]


def build(seed, n):
    r = Rng(seed, n)
    label = make_label(r)
    lead = make_name(r)
    k = KS[(n + seed * 4) % 10]
    feats = make_features(r, k)
    show_title = r.chance(60)
    show_closed = r.chance(40)
    head = intro(r, lead, label)
    layout = (n + seed) % 3
    if layout == 0:
        text = render_table(r, head, feats, show_title, show_closed)
    elif layout == 1:
        text = render_prose(r, head, feats, show_title, show_closed)
    else:
        text = render_packet(r, head, feats, show_title, show_closed)
    closing = r.pick(CLOSINGS)
    if closing:
        text = text + "\n\n" + closing
    facts = {
        "build_label": label,
        "qa_lead": lead,
        "features": [
            {
                "feature_id": f["feature_id"],
                "area": f["area"],
                "change_type": f["change_type"],
                "platform_count": f["platform_count"],
                "open_crash_bugs": f["open_crash_bugs"],
            }
            for f in feats
        ],
    }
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
        bump = 0
        while key in seen:
            bump += 1
            text, facts = build(a.seed + 1000 * bump, n)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t317-{n:02d}", "sample_no": 317, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
