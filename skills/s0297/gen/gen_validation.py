#!/usr/bin/env python3
"""Blind validation cases: web administrators informing site users."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 297

SITES = [
    "Northline Civic Portal",
    "Bramble Freight Desk",
    "Oster Mailroom Portal",
    "Cedar Municipal Store",
    "Vesper Clinic Portal",
    "Lumen Parts Counter",
    "Ashford Library Portal",
    "Kite Harbor Booking",
    "Redlane Transit Portal",
    "Mallow Grocery Store",
    "Pinion Credit Union Portal",
    "Sable Workshop Store",
    "Ironwharf Marina Portal",
    "Tansy County Portal",
    "Goldreed Market Store",
    "Helve Tools Portal",
    "Orchard Row Store",
    "Westferry Tickets Portal",
    "Cinder Warehouse Desk",
    "Yarrow Bakery Counter",
]

SYSTEMS = [
    "Checkout lane",
    "Order lookup",
    "Photo cache",
    "Sign in form",
    "Card processor",
    "Team handbook",
    "Phone client",
    "Catalog browse",
    "Password reset",
    "Parcel tracker",
    "Stored value",
    "Page cache",
    "Back office",
    "Returns window",
    "Find cluster",
    "Receipt mailer",
    "Map pictures",
    "Quote sheets",
    "Member roster",
    "Help articles",
]

CLERKS = [
    "Hale",
    "Soto",
    "Ibarra",
    "Novak",
    "Berg",
    "Cho",
    "Adler",
    "Kemp",
    "Ruiz",
    "Dahl",
]

PLACES = [
    "ops room north",
    "north cage",
    "annex bench",
    "glass office",
    "night desk",
    "east counter",
    "lower loft",
    "red workstation",
    "quiet corner",
    "wire closet",
]

MARKS = [
    "alpha",
    "bravo",
    "charlie",
    "delta",
    "echo",
    "foxtrot",
    "golf",
    "hotel",
    "india",
    "juliet",
]

PREFIXES = ["INC", "CHG", "REL", "REQ", "WO", "NTF"]

NATURAL = {
    "incident_open": "INC",
    "incident_resolved": "INC",
    "planned_change": "CHG",
    "released_update": "REL",
}

KIND_CUES = {
    "incident_open": ["Investigating", "open incident", "ongoing"],
    "incident_resolved": ["Resolved", "fix confirmed"],
    "planned_change": ["Scheduled change", "planned maintenance"],
    "released_update": ["Deployed", "released to production"],
}

AUD_CUES = {
    "public": ["customer-facing", "public site"],
    "internal": ["internal only", "staff tools"],
}

IMP_CUES = {
    "outage": ["full outage", "site down"],
    "degraded": ["degraded", "slow responses"],
    "none": ["no user impact", "no disruption"],
}

ALL_CUES = []
for _group in (KIND_CUES, AUD_CUES, IMP_CUES):
    for _cues in _group.values():
        ALL_CUES.extend(_cues)

# Shapes stay fixed so every part of the task is present. Wording does not.
ROW_PLANS = [
    [
        ("public", "incident_open", "outage"),
        ("public", "incident_resolved", "degraded"),
        ("public", "released_update", "none"),
        ("internal", "planned_change", "none"),
    ],
    [
        ("public", "incident_resolved", "outage"),
    ],
    [
        ("public", "planned_change", "none"),
        ("internal", "incident_open", "outage"),
        ("public", "incident_resolved", "none"),
        ("public", "released_update", "degraded"),
        ("internal", "released_update", "none"),
    ],
    [
        ("public", "released_update", "none"),
    ],
    [
        ("public", "incident_open", "none"),
        ("public", "planned_change", "outage"),
        ("public", "released_update", "outage"),
        ("internal", "incident_resolved", "degraded"),
        ("public", "incident_resolved", "degraded"),
        ("internal", "planned_change", "degraded"),
    ],
    [
        ("public", "planned_change", "degraded"),
        ("public", "planned_change", "none"),
        ("public", "planned_change", "outage"),
    ],
    [
        ("public", "incident_open", "degraded"),
        ("public", "incident_open", "outage"),
    ],
    [
        ("internal", "incident_open", "outage"),
        ("internal", "released_update", "none"),
        ("public", "incident_resolved", "none"),
        ("public", "planned_change", "degraded"),
    ],
    [
        ("public", "released_update", "outage"),
        ("public", "incident_open", "degraded"),
        ("public", "planned_change", "none"),
    ],
    [
        ("public", "incident_resolved", "none"),
        ("public", "planned_change", "degraded"),
        ("public", "released_update", "none"),
        ("public", "incident_open", "outage"),
        ("internal", "incident_resolved", "none"),
        ("internal", "planned_change", "outage"),
        ("public", "released_update", "degraded"),
    ],
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def digest_int(seed, n):
    return int.from_bytes(digest(seed, n)[:8], "big")


def shuffled(seed, tag, items):
    keyed = []
    for i, item in enumerate(items):
        rank = digest(seed, f"{tag}-{i}")
        keyed.append((rank, i, item))
    keyed.sort()
    return [item for _rank, _i, item in keyed]


def take_cue(seed, tag, group, value, cues, memory):
    used = memory.setdefault((group, value), set())
    fresh = [cue for cue in cues if cue not in used]
    pool = fresh if fresh else list(cues)
    cue = pool[digest_int(seed, tag) % len(pool)]
    used.add(cue)
    return cue


def take_prefix(seed, tag, kind, mode):
    natural = NATURAL[kind]
    others = [prefix for prefix in PREFIXES if prefix != natural]
    h = digest_int(seed, tag)
    if mode == "mismatch":
        return others[h % len(others)]
    if mode == "natural":
        return natural
    if h % 3 == 0:
        return natural
    return others[h % len(others)]


def take_ticket(seed, tag, prefix, used, width):
    h = digest_int(seed, tag)
    if width == 2:
        lo, hi = 10, 99
    elif width == 3:
        lo, hi = 100, 999
    elif width == 4:
        lo, hi = 1000, 9999
    else:
        lo, hi = 10000, 99999
    span = hi - lo + 1
    start = h % span
    for step in range(span):
        num = lo + ((start + step) % span)
        ticket = f"{prefix}-{num}"
        if ticket not in used:
            used.add(ticket)
            return ticket
    raise SystemExit(1)


def build_entries(seed, row_i, plan, memory):
    systems = shuffled(seed, f"sys-{row_i}", SYSTEMS)
    used = set()
    width = (2, 3, 4, 5)[digest_int(seed, f"width-{row_i}") % 4]
    built = []
    for j, (audience, kind, impact) in enumerate(plan):
        tag = f"row{row_i}-e{j}"
        if j == 0:
            mode = "mismatch"
        elif j == 1:
            mode = "natural"
        else:
            mode = "mixed"
        prefix = take_prefix(seed, f"pfx-{tag}", kind, mode)
        entry = {
            "ticket": take_ticket(seed, f"num-{tag}", prefix, used, width),
            "system": systems[j],
            "kind": kind,
            "audience": audience,
            "impact": impact,
            "kind_cue": take_cue(
                seed, f"kc-{tag}", "kind", kind, KIND_CUES[kind], memory
            ),
            "aud_cue": take_cue(
                seed, f"ac-{tag}", "aud", audience, AUD_CUES[audience], memory
            ),
            "imp_cue": take_cue(
                seed, f"ic-{tag}", "imp", impact, IMP_CUES[impact], memory
            ),
        }
        built.append(entry)
    return shuffled(seed, f"ord-{row_i}", built)


def header_lines(style, clerk, place, mark, site):
    if style == 0:
        return [
            "Night book photocopy",
            f"Clerk on the photocopy: {clerk}",
            f"Copied at: {place}",
            f"Packet mark {mark}",
            "Name printed on the source",
            site,
            "Photocopy of the night book, kept in written order.",
        ]
    if style == 1:
        return [
            "Advisory packet extract",
            site,
            f"Scribe: {clerk}",
            f"Room note: {place}",
            f"Packet mark {mark}",
            "Extract pulled from the advisory packet, item order as written.",
        ]
    if style == 2:
        return [
            "Clipboard register",
            f"Packet mark {mark}",
            f"{clerk} carried the clipboard from {place}.",
            "Name printed on the source",
            site,
            "Clipboard copied before the morning shift, row order as written.",
        ]
    if style == 3:
        return [
            "Bridge transcript",
            "Start of recording, name spoken alone",
            site,
            f"Logger: {clerk}",
            f"Place heard: {place}",
            f"Packet mark {mark}",
            "Transcript typed from the bridge recording, turn order as written.",
        ]
    if style == 4:
        return [
            "Binder clip",
            f"Shelf: {place}",
            f"Filed by: {clerk}",
            site,
            f"Packet mark {mark}",
            "Photograph log of the binder clip, tab order as written.",
        ]
    if style == 5:
        return [
            "Queue cards",
            f"Packet mark {mark}",
            site,
            f"Stacked by: {clerk}",
            f"Stack room: {place}",
            "Cards copied off the desk stack, stack order as written.",
        ]
    if style == 6:
        return [
            "Weekly folder notes",
            f"Note taker: {clerk}",
            site,
            f"Folder spot: {place}",
            f"Packet mark {mark}",
            "Folder notes typed before the weekly rewrite, note order as written.",
        ]
    if style == 7:
        return [
            "Vendor window sheet",
            f"Counter spot: {place}",
            site,
            f"Packet mark {mark}",
            f"Held by: {clerk}",
            "Vendor sheet left at the counter, window order as written.",
        ]
    if style == 8:
        return [
            "Monitor margin copy",
            site,
            f"Packet mark {mark}",
            f"Copied beside: {place}",
            f"Annotator: {clerk}",
            "Handwritten margins copied off the monitor print, margin order as written.",
        ]
    if style == 9:
        return [
            "Release desk printout",
            f"Packet mark {mark}",
            f"Taken from: {place}",
            site,
            f"Counter: {clerk}",
            "Desk printout saved as prose, paragraph order as written.",
        ]
    raise SystemExit(1)


def entry_body(style, index, entry, clerk):
    ticket = entry["ticket"]
    system = entry["system"]
    kind_cue = entry["kind_cue"]
    aud_cue = entry["aud_cue"]
    imp_cue = entry["imp_cue"]
    if style == 0:
        return (
            f"Item {index + 1} concerns {system} under {ticket}. "
            f"The night clerk left the words {kind_cue} in the margin, "
            f"marked the line {aud_cue}, and described {imp_cue}. "
            f"The rest of that row was blank."
        )
    if style == 1:
        return (
            f"People on {system} would meet {imp_cue}. "
            f"The audience mark is {aud_cue}. "
            f"The scribe copied {kind_cue}. "
            f"The paper id is {ticket}. "
            f"No speaker was attached."
        )
    if style == 2:
        return (
            f"The clipboard row for {ticket} names {system}. "
            f"Whoever filled it in wrote {kind_cue}, then {aud_cue}, "
            f"and the effect they saw was {imp_cue}. "
            f"The ink was clear."
        )
    if style == 3:
        total = (20 * 60) + 5 + (index * 13)
        stamp = f"{total // 60:02d}:{total % 60:02d}"
        return (
            f"At {stamp} {clerk} said {system} under {ticket} is {aud_cue}. "
            f"The words they used were {kind_cue}. "
            f"They finished with {imp_cue}. "
            f"Nobody interrupted that turn."
        )
    if style == 4:
        return (
            f"The tab note says {kind_cue}. "
            f"They recorded {imp_cue} against {ticket}. "
            f"It reaches {aud_cue}. "
            f"The application listed is {system}. "
            f"The tab was still in the clip."
        )
    if style == 5:
        return (
            f"The card names {system}. "
            f"Reach on the card is {aud_cue}. "
            f"The ink says {kind_cue}. "
            f"Users would meet {imp_cue}. "
            f"The corner id is {ticket}. "
            f"The card was fully filled in."
        )
    if style == 6:
        return (
            f"Under {ticket} the felt result was {imp_cue}. "
            f"The note called out {system}. "
            f"Beside it someone wrote {kind_cue}. "
            f"The reach stamp says {aud_cue}. "
            f"The folder margin had no more writing."
        )
    if style == 7:
        return (
            f"This window reaches {aud_cue}. "
            f"The sheet phrase is {kind_cue}. "
            f"Work sits on {system} under {ticket}. "
            f"The feeling they noted is {imp_cue}. "
            f"No second sheet was stapled there."
        )
    if style == 8:
        return (
            f"In the margin beside the graph for {system}, the annotator put "
            f"{kind_cue} and {imp_cue}, tagged {ticket}, and added {aud_cue}. "
            f"The graph line itself was not copied."
        )
    if style == 9:
        return (
            f"The printout carries {kind_cue} next to {ticket}. "
            f"It is marked {aud_cue}. "
            f"The consequence line is {imp_cue}. "
            f"The application on that line is {system}. "
            f"The footer on that paragraph was empty."
        )
    raise SystemExit(1)


CLOSES = [
    "End of the night book.",
    "End of the advisory extract.",
    "End of the clipboard.",
    "End of the transcript.",
    "End of the binder clip.",
    "End of the card stack.",
    "End of the folder notes.",
    "End of the vendor sheet.",
    "End of the margin copy.",
    "End of the desk printout.",
]


def render(style, site, entries, clerk, place, mark):
    bodies = [entry_body(style, i, entry, clerk) for i, entry in enumerate(entries)]
    header = header_lines(style, clerk, place, mark, site)
    close = CLOSES[style]
    shell = "\n".join(header + [close])
    for cue in ALL_CUES:
        if cue in shell:
            raise SystemExit(1)
    if f"\n{site}\n" not in ("\n" + "\n".join(header) + "\n"):
        raise SystemExit(1)
    for entry, body in zip(entries, bodies):
        for snippet in (
            entry["ticket"],
            entry["system"],
            entry["kind_cue"],
            entry["aud_cue"],
            entry["imp_cue"],
        ):
            if body.count(snippet) != 1:
                raise SystemExit(1)
        for cue in ALL_CUES:
            if cue in (entry["kind_cue"], entry["aud_cue"], entry["imp_cue"]):
                continue
            if cue in body:
                raise SystemExit(1)
    parts = ["\n".join(header), *bodies, close]
    return "\n\n".join(parts) + "\n"


def build_rows(seed, n):
    memory = {}
    sites = shuffled(seed, "sites", SITES)
    styles = shuffled(seed, "styles", list(range(10)))
    clerks = shuffled(seed, "clerks", CLERKS)
    places = shuffled(seed, "places", PLACES)
    rows = []
    for i in range(n):
        plan = ROW_PLANS[i % len(ROW_PLANS)]
        entries = build_entries(seed, i, plan, memory)
        site = sites[i % len(sites)]
        text = render(
            styles[i % len(styles)],
            site,
            entries,
            clerks[i % len(clerks)],
            places[i % len(places)],
            MARKS[i % len(MARKS)],
        )
        if text.count(site) != 1:
            raise SystemExit(1)
        for entry in entries:
            if text.count(entry["ticket"]) != 1:
                raise SystemExit(1)
            if text.count(entry["system"]) != 1:
                raise SystemExit(1)
        facts_entries = []
        for entry in entries:
            facts_entries.append(
                {
                    "ticket": entry["ticket"],
                    "system": entry["system"],
                    "kind": entry["kind"],
                    "audience": entry["audience"],
                    "impact": entry["impact"],
                }
            )
        rows.append(
            {
                "id": f"v-t297-{i:02d}",
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": {"site_name": site, "entries": facts_entries},
            }
        )
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    for row in build_rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
