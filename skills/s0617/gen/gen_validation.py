import argparse
import hashlib
import json
import sys

CUES = {
    "book": ["book", "volume"],
    "dvd": ["dvd", "disc"],
    "equipment": ["equipment", "laptop", "projector"],
}
CATS = ["book", "dvd", "equipment"]

LIBRARIES = [
    "Westhaven Public Library",
    "Fairmont Community Library",
    "Cedar Hollow Branch",
    "Marbury Public Library",
    "Eastgate Community Library",
    "Larkspur Public Library",
    "Dunmore Branch Library",
    "Riverton Public Library",
    "Ashcombe Community Library",
    "Pinevale Public Library",
]

PERIODS = [
    "Spring Term 2031",
    "Autumn 2030",
    "Winter Reading Cycle 2029",
    "Summer Session 2031",
    "Q2 2031",
    "Fall Term 2030",
    "Midyear 2031",
    "Spring 2030",
    "Year-End 2029",
    "Q4 2030",
]

ITEMS = {
    "book": [
        "Atlas of Coastal Birds",
        "Ledger of Tides",
        "Cartographer's Almanac",
        "The Quiet Orchard",
        "Founders of the Vale",
        "A Grammar of Mosses",
        "Brass and Bell",
        "The Long Meridian",
        "Saltmarsh Field Notes",
        "Compendium of Fables",
    ],
    "dvd": [
        "Northern Lights Suite",
        "Deep Reef Feature",
        "The Glass Harbor",
        "Meridian in Motion",
        "Ember and Ash",
        "The Silent Foundry",
        "Copper Sky Sessions",
        "Tides of the North",
        "The Wandering Lens",
        "Echoes of the Delta",
    ],
    "equipment": [
        "Field Kit 7",
        "Survey Rig 2",
        "Tripod Stand 4",
        "Sighting Scope 1",
        "Handset 9",
        "Meter Case 3",
        "Cable Reel 5",
        "Signal Box 8",
        "Probe Set 6",
        "Gauge Kit 2",
    ],
}


def rng_bytes(seed, n, attempt, length=8192):
    out = b""
    i = 0
    while len(out) < length:
        out += hashlib.sha256(f"{seed}-{n}-{attempt}-{i}".encode()).digest()
        i += 1
    return out[:length]


class R:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def nxt(self):
        b = self.d[self.p % len(self.d)]
        self.p += 1
        return b

    def idx(self, n):
        return self.nxt() % n

    def pick(self, seq):
        return seq[self.idx(len(seq))]

    def randint(self, a, b):
        return a + self.nxt() % (b - a + 1)


def fold(s):
    out = []
    prev_space = False
    in_digit = False
    for ch in s:
        if ch.isdigit():
            if not in_digit:
                out.append("0")
                in_digit = True
            prev_space = False
        else:
            in_digit = False
            if ch.isspace():
                if not prev_space:
                    out.append(" ")
                prev_space = True
            else:
                out.append(ch.lower())
                prev_space = False
    return "".join(out).strip()


def norm_input(s):
    return " ".join(s.lower().split())


def make_entries(r):
    count = r.randint(3, 6)
    offset = r.randint(0, 2)
    cats = [CATS[(offset + i) % 3] for i in range(count)]
    used = set()
    entries = []
    for cat in cats:
        pool = ITEMS[cat]
        idx = r.idx(len(pool))
        while pool[idx] in used:
            idx = (idx + 1) % len(pool)
        used.add(pool[idx])
        item = pool[idx]
        cue = r.pick(CUES[cat])
        checkouts = r.randint(0, 60)
        overdue = r.randint(0, checkouts)
        entries.append({
            "item": item,
            "category": cat,
            "checkouts": checkouts,
            "overdue": overdue,
            "cue": cue,
        })
    return entries


def render(template, library, period, entries):
    if template == 0:
        lines = [
            f"{library} - Circulation & Materials Register",
            f"Reporting period: {period}",
            "",
            "Item | Class | Out | Overdue",
        ]
        for e in entries:
            lines.append(f'{e["item"]} | {e["cue"]} | {e["checkouts"]} | {e["overdue"]}')
        return "\n".join(lines)
    if template == 1:
        lines = [f"Front desk log, {library}. Period: {period}."]
        for e in entries:
            lines.append(f'- {e["item"]} ({e["cue"]}): {e["checkouts"]} checkouts, {e["overdue"]} overdue.')
        return "\n".join(lines)
    if template == 2:
        lines = [f"{library} circulation summary for {period}"]
        for cat in CATS:
            group = [e for e in entries if e["category"] == cat]
            if not group:
                continue
            lines.append("")
            lines.append(cat.upper())
            for e in group:
                lines.append(f'- {e["item"]} [{e["cue"]}] out {e["checkouts"]}, overdue {e["overdue"]}')
        return "\n".join(lines)
    if template == 3:
        lines = [library, f"{period} circulation tally"]
        for e in entries:
            lines.append(f'{e["item"]:<32}{e["cue"]:<12}{e["checkouts"]:>5}{e["overdue"]:>6}')
        return "\n".join(lines)
    if template == 4:
        lines = [f"During {period}, {library} circulated these items."]
        for e in entries:
            lines.append(f'The {e["cue"]} "{e["item"]}" went out {e["checkouts"]} times with {e["overdue"]} overdue.')
        return "\n".join(lines)
    lines = [f"# {library} - {period}", "item,class,checkouts,overdue"]
    for e in entries:
        lines.append(f'"{e["item"]}",{e["cue"]},{e["checkouts"]},{e["overdue"]}')
    return "\n".join(lines)


def build_row(seed, n, attempt):
    data = rng_bytes(seed, n, attempt)
    r = R(data)
    library = r.pick(LIBRARIES)
    period = r.pick(PERIODS)
    entries = make_entries(r)
    template = r.idx(6)
    text = render(template, library, period, entries)
    token = hashlib.sha256(f"{seed}-{n}-{attempt}-id".encode()).hexdigest()[:12]
    facts = {
        "library": library,
        "period": period,
        "log": [
            {
                "item": e["item"],
                "category": e["category"],
                "checkouts": e["checkouts"],
                "overdue": e["overdue"],
            }
            for e in entries
        ],
    }
    return {"id": f"v-{token}", "sample_no": 617, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10, dest="per_task")
    args = ap.parse_args()
    n_rows = args.per_task
    limit = max(1, n_rows // 2)
    seen_inputs = set()
    seen_ids = set()
    wording_counts = {}
    for n in range(n_rows):
        attempt = 0
        while True:
            row = build_row(args.seed, n, attempt)
            ni = norm_input(row["input"])
            w = fold(row["input"])
            if ni in seen_inputs or row["id"] in seen_ids:
                attempt += 1
                continue
            if wording_counts.get(w, 0) >= limit:
                attempt += 1
                continue
            break
        seen_inputs.add(ni)
        seen_ids.add(row["id"])
        wording_counts[w] = wording_counts.get(w, 0) + 1
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
