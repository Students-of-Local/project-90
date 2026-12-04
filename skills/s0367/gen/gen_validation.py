import argparse
import hashlib
import json
import sys

SAMPLE_NO = 367

SEVERITIES = ["critical", "high", "medium", "low", "informational"]
STATUSES = ["open", "remediated", "accepted", "false_positive"]
SEV_CUES = {
    "critical": ["critical", "sev 1"],
    "high": ["high", "sev 2"],
    "medium": ["medium", "moderate", "sev 3"],
    "low": ["low", "sev 4"],
    "informational": ["informational", "info", "sev 5"],
}
STAT_CUES = {
    "open": ["open", "unresolved"],
    "remediated": ["remediated", "fixed"],
    "accepted": ["accepted", "risk accepted"],
    "false_positive": ["false positive", "not reproducible"],
}
COUNTS = [1, 5, 3, 2, 4, 4, 3, 3, 4, 2]
STYLES = ["pt3", "fnd", "iss4", "bug", "vln", "note", "pt", "case", "pt3", "iss4"]
MONTHS = [
    "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
]
TESTERS = [
    "Rowan Hale", "Casey Ng", "Priya Shah", "Ellis Moore",
    "Quinn Adler", "Mina Brooks", "Evan Cho", "Noor Ellison",
]
MARKS = [
    "anchor", "basin", "cinder", "drift", "ember", "flint", "grove", "hazel",
    "inlet", "juniper", "keel", "lattice", "meadow", "needle", "orbit", "prairie",
    "quartz", "ridge", "spruce", "thistle", "upland", "valley", "willow", "yarrow",
    "zephyr", "marble", "cobalt", "linen", "amber", "birch",
]
BATCHES = ["Amber", "Birch", "Cobalt", "Dune", "Elm", "Fern", "Granite", "Heath"]
DISTRACTORS = [
    "The lobby kiosk was taken off the scope sheet before the window and has no writeup line.",
    "The badge printer VLAN was withdrawn before testing and is not a writeup line.",
    "The guest wireless check was connectivity only and is not a writeup line.",
    "The marketing TLS check was a pass and is not a writeup line.",
    "Travel receipts and the bench password rotation are admin and are not writeup lines.",
    "The loaner laptop return is admin and is not a writeup line.",
]
TOOLS = [
    "Tooling was a browser proxy and a credentialed crawler.",
    "Tooling was a credentialed crawler and a screenshot vault.",
    "Tooling was a browser proxy, and exploit demos were not kept.",
]
PURPOSES = [
    "Source notes for the penetration test findings writeup.",
    "Huddle to document the penetration test findings.",
    "Field sheet used to document the penetration test findings.",
    "Evidence index for the penetration test findings writeup.",
    "Daily log backing the penetration test findings.",
    "Grid to document the penetration test findings.",
    "Board dump for the penetration test findings writeup.",
    "Working papers to document the penetration test findings.",
    "Asset notes for the penetration test findings writeup.",
    "Memorandum to document the penetration test findings.",
]
METHODS = [
    "The tester used an authenticated session and saved these notes for the report writer.",
    "This huddle covers the issues the tester wants carried into the client writeup.",
    "Rows on this sheet are the issues that go into the writeup.",
    "Captions here match the shots the report writer will paste into the writeup.",
    "Entries in this log are the issues to carry into the writeup.",
    "Only the grid rows go into the writeup. Scratch notes stay in the vault.",
    "Only the cards in this dump go into the writeup.",
    "Join Part A to Part B by tag before the client findings are written.",
    "Bullets under an asset belong to that asset in the writeup.",
    "Paragraphs here are what the report writer should turn into the findings section.",
]
TITLES = [
    "Reflected script in catalog query",
    "Stale service account on the bastion",
    "Directory listing on the intake folder",
    "Missing lockout on the sign-in form",
    "Token replay against the session cookie",
    "Unrestricted upload type on the intake",
    "Debug trace left on the health route",
    "Weak cipher on the management listener",
    "Backup archive left on the transfer node",
    "Stored markup in the profile field",
    "Reset link does not expire",
    "Admin path reachable without a role check",
    "Server banner names the product build",
    "Cross-tenant object reference",
    "Outdated library on the reporting node",
    "Predictable reset token in the mail link",
    "World-readable archive in the drop folder",
    "Session cookie missing the secure flag",
    "Anonymous bind on the directory",
    "Extra route left deployed",
]
ENGAGEMENTS = [
    ("Harborline Portal Review", [
        "portal.harborline.example",
        "jump.harborline.example",
        "wiki.harborline.example",
        "files.harborline.example",
        "sso.harborline.example",
    ]),
    ("Lakeshore API Exercise", [
        "api.lakeshore.example",
        "crm.lakeshore.example",
        "batch.lakeshore.example",
        "edge.lakeshore.example",
        "lab.lakeshore.example",
    ]),
    ("Cedar Ridge Intranet Test", [
        "intra.cedarridge.example",
        "wiki.cedarridge.example",
        "files.cedarridge.example",
        "hr.cedarridge.example",
        "jump.cedarridge.example",
    ]),
    ("Brightmill Vendor Portal", [
        "vendor.brightmill.example",
        "files.brightmill.example",
        "sso.brightmill.example",
        "lab.brightmill.example",
        "edge.brightmill.example",
    ]),
    ("Oak Street Payments Review", [
        "pay.oakstreet.example",
        "sso.oakstreet.example",
        "batch.oakstreet.example",
        "edge.oakstreet.example",
        "lab.oakstreet.example",
    ]),
    ("Westfield HR Application", [
        "hr.westfield.example",
        "files.westfield.example",
        "wiki.westfield.example",
        "lab.westfield.example",
        "edge.westfield.example",
    ]),
    ("Pinecone Analytics Assessment", [
        "bi.pinecone.example",
        "batch.pinecone.example",
        "lab.pinecone.example",
        "edge.pinecone.example",
        "files.pinecone.example",
    ]),
    ("Red Lantern Shop Test", [
        "shop.redlantern.example",
        "pay.redlantern.example",
        "sso.redlantern.example",
        "files.redlantern.example",
        "edge.redlantern.example",
    ]),
    ("Silverbrook Identity Review", [
        "idm.silverbrook.example",
        "sso.silverbrook.example",
        "vpn.silverbrook.example",
        "lab.silverbrook.example",
        "files.silverbrook.example",
    ]),
    ("Maple Court Claims Portal", [
        "claims.maplecourt.example",
        "files.maplecourt.example",
        "sso.maplecourt.example",
        "batch.maplecourt.example",
        "hr.maplecourt.example",
    ]),
]
ALL_CUES = [cue for group in (SEV_CUES, STAT_CUES) for phrases in group.values() for cue in phrases]


class Stream:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return digest

    def uint(self, mod):
        return int.from_bytes(self.take()[:8], "big") % mod


def fail(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def contains_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else " "
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else " "
        if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
            return True
        start = i + 1


def fold_ws(text):
    return " ".join(text.lower().split())


def fold_wording(text):
    chars = []
    prev_digit = False
    for ch in text.lower():
        if ch.isdigit():
            if not prev_digit:
                chars.append("0")
            prev_digit = True
        else:
            chars.append(ch)
            prev_digit = False
    return " ".join("".join(chars).split())


def filing_mark(i):
    if i < len(MARKS):
        return MARKS[i]
    return MARKS[i % len(MARKS)] + " " + MARKS[(i // len(MARKS)) % len(MARKS)]


def engagement_name(i):
    base = ENGAGEMENTS[i % 10][0]
    if i < 10:
        return base
    return base + " " + BATCHES[(i // 10 - 1) % len(BATCHES)]


def hosts_for(i, k):
    hosts = ENGAGEMENTS[i % 10][1]
    slot = i % 10
    if slot == 2:
        return [hosts[0]] * k
    if slot == 5 and k >= 2:
        chosen = [hosts[0], hosts[0]]
        for j in range(k - 2):
            chosen.append(hosts[1 + (j % (len(hosts) - 1))])
        return chosen
    return [hosts[j % len(hosts)] for j in range(k)]


def make_id(style, i, j):
    if i % 10 == 3:
        n = 4 + j
    else:
        n = 120 + (i % 10) * 13 + j * 3 + (i // 10) * 100
    if style == "pt3":
        return f"PT-{n:03d}"
    if style == "fnd":
        return f"FND-{n}"
    if style == "iss4":
        return f"ISS-{n:04d}"
    if style == "bug":
        return f"BUG-{n:03d}"
    if style == "vln":
        return f"VLN-{n}"
    if style == "note":
        return f"NOTE-{n}"
    if style == "pt":
        return f"PT-{n}"
    if style == "case":
        return f"CASE-{n}"
    fail("bad id style")


def enums_for(i, j, stream):
    if i % 10 == 1:
        return SEVERITIES[j % 5], STATUSES[j % 4]
    if j == 0:
        return SEVERITIES[i % 5], STATUSES[i % 4]
    if i % 10 == 4 and j == 1:
        return "informational", "false_positive"
    return SEVERITIES[stream.uint(5)], STATUSES[stream.uint(4)]


def build_findings(i, stream, phase, title_shift):
    k = COUNTS[i % 10]
    hosts = hosts_for(i, k)
    style = STYLES[i % 10]
    findings = []
    for j in range(k):
        sev, stat = enums_for(i, j, stream)
        sev_cue = SEV_CUES[sev][(i + 2 * j + phase) % len(SEV_CUES[sev])]
        stat_cue = STAT_CUES[stat][(i // 4 + j + phase) % len(STAT_CUES[stat])]
        findings.append({
            "id": make_id(style, i, j),
            "host": hosts[j],
            "title": TITLES[(title_shift + i * 3 + j) % len(TITLES)],
            "severity": sev,
            "status": stat,
            "sev_cue": sev_cue,
            "stat_cue": stat_cue,
        })
    return findings


def header_block(style, engagement):
    if style % 2 == 0:
        return f"Log header: {engagement}"
    return f"Log header - {engagement}"


def prose_block(f, j):
    host, title, fid = f["host"], f["title"], f["id"]
    sev_cue, stat_cue = f["sev_cue"], f["stat_cue"]
    kind = j % 3
    if kind == 0:
        return (
            f"On {host} the note to write is {title}. "
            f"Tracker tag {fid}. I have the rating as {sev_cue} and the disposition as {stat_cue}."
        )
    if kind == 1:
        return (
            f"Tracker tag {fid} names {title}. It was recorded on {host}. "
            f"Disposition {stat_cue}. Rating {sev_cue}."
        )
    return (
        f"Write up {title} for asset {host}. The tag is {fid}, the rating is {sev_cue}, "
        f"and the disposition is {stat_cue}."
    )


def preface(i, engagement, tester, date, distractor, tool):
    day = int(date.split()[0])
    month = date.split()[1]
    t = i % 10
    return [
        PURPOSES[t],
        header_block(t, engagement),
        f"Tester: {tester}",
        f"Date: {date}",
        f"Work window {date} through {day + 4} {month} 2026.",
        tool,
        "The rules bar denial of service and social engineering.",
        distractor,
        f"Internal filing mark {filing_mark(i)}.",
        "In-scope assets are only the ones written in these notes.",
        METHODS[t],
    ]


def render(i, engagement, findings, tester, date, distractor, tool):
    t = i % 10
    pre = preface(i, engagement, tester, date, distractor, tool)
    blocks = []
    if t == 0:
        blocks = [
            f"From: {tester} <notes@fieldtest.example>",
            "To: Report desk <reports@fieldtest.example>",
            "Subject: Notes for the writeup",
            *pre,
            "Please carry each note into the client writeup.",
        ]
        for j, f in enumerate(findings):
            blocks.append(prose_block(f, j))
        blocks.append("The packet can go to the client once the writeup is assembled.")
    elif t == 1:
        blocks = [
            "Minutes",
            f"Recorder: {tester}",
            *pre,
            "We walked each issue once, in the order here.",
        ]
        for f in findings:
            blocks.append(
                f"{f['id']} sits on {f['host']}. Headline wording is {f['title']}. "
                f"Rating phrase we agreed: {f['sev_cue']}. The sheet shows {f['stat_cue']}."
            )
        blocks.append("The appendix gets formatted after this huddle.")
    elif t == 2:
        blocks = [
            "FIELD SHEET",
            f"Sheet owner: {tester}",
            *pre,
            "Columns run asset, then headline, then tag, then rating, then disposition.",
        ]
        for f in findings:
            blocks.append(
                f"{f['host']} | {f['title']} | {f['id']} | {f['sev_cue']} | {f['stat_cue']}"
            )
        blocks.append("End of sheet.")
    elif t == 3:
        blocks = [
            "Evidence index",
            f"Indexer: {tester}",
            *pre,
            "Each caption is one evidence item the report should carry. Screenshots stay in the vault.",
        ]
        for j, f in enumerate(findings):
            letter = chr(ord("A") + j)
            blocks.append(
                f"Caption {letter}. System named {f['host']}. What the shot shows: {f['title']}. "
                f"Tag painted on the shot: {f['id']}. Analyst mark {f['sev_cue']}. Later state {f['stat_cue']}."
            )
        blocks.append("End of index.")
    elif t == 4:
        blocks = [
            "DAILY LOG",
            f"Tester on site: {tester}",
            *pre,
            "Room note: bench, no production writes.",
        ]
        for j, f in enumerate(findings):
            stamp = f"{9 + j:02d}:{10 + j * 7:02d}"
            kind = j % 3
            if kind == 0:
                blocks.append(
                    f"{stamp}  Saw {f['title']} while on {f['host']}. Tagged {f['id']}. "
                    f"Called the rating {f['sev_cue']}. Wrote the state as {f['stat_cue']}."
                )
            elif kind == 1:
                blocks.append(
                    f"{stamp}  Tag {f['id']} rated {f['sev_cue']} on {f['host']}. "
                    f"State {f['stat_cue']}. Headline {f['title']}."
                )
            else:
                blocks.append(
                    f"{stamp}  Asset {f['host']} state {f['stat_cue']}. "
                    f"Headline {f['title']}. Rating {f['sev_cue']}. Tag {f['id']}."
                )
        blocks.append("Log closed.")
    elif t == 5:
        blocks = [
            "Transmittal",
            f"Sender: {tester}",
            *pre,
            "Attach the grid to the report draft.",
            "Grid columns in this order: disposition, rating, tag, headline, asset",
        ]
        for f in findings:
            blocks.append(
                f"{f['stat_cue']}, {f['sev_cue']}, {f['id']}, {f['title']}, {f['host']}"
            )
        blocks.append("Grid ends. Scratch proxy notes from the first day were not copied into the grid.")
    elif t == 6:
        blocks = [
            "Board dump",
            "Queue: external documentation",
            f"Exported by: {tester}",
            *pre,
        ]
        for j, f in enumerate(findings):
            if j % 2 == 0:
                blocks.append("\n".join([
                    f"Card {f['id']}",
                    f"  asset {f['host']}",
                    f"  headline {f['title']}",
                    f"  rating {f['sev_cue']}",
                    f"  disposition {f['stat_cue']}",
                ]))
            else:
                blocks.append("\n".join([
                    f"Card {f['id']}",
                    f"  disposition {f['stat_cue']}",
                    f"  rating {f['sev_cue']}",
                    f"  headline {f['title']}",
                    f"  asset {f['host']}",
                ]))
        blocks.append("End of dump.")
    elif t == 7:
        blocks = [
            "Working papers, two parts",
            f"Compiler: {tester}",
            *pre,
            "Part A is the observation list from the crawler notes. Part B is the disposition overlay from the retest hour. The writeup should carry one entry per tag, using the headline and asset from Part A and the rating and disposition from Part B.",
            "Part A",
        ]
        for f in findings:
            blocks.append(f"{f['id']} :: {f['host']} :: {f['title']}")
        blocks.append("Part B")
        for f in findings:
            blocks.append(f"{f['id']} :: rating {f['sev_cue']} :: disposition {f['stat_cue']}")
        blocks.append("No other tags belong in the writeup.")
    elif t == 8:
        blocks = [
            "Site notes grouped by asset",
            f"Author: {tester}",
            *pre,
        ]
        last = None
        for f in findings:
            if f["host"] != last:
                blocks.append(f"Asset {f['host']}")
                last = f["host"]
            blocks.append(
                f"- {f['title']} (tag {f['id']}), rating {f['sev_cue']}, disposition {f['stat_cue']}."
            )
        blocks.append("End of site notes.")
    else:
        blocks = [
            "Memorandum",
            "To: documentation owner",
            f"From: {tester}",
            "Re: source notes",
            *pre,
            "Use these paragraphs as the source for the findings section.",
        ]
        for j, f in enumerate(findings):
            blocks.append(prose_block(f, j + 1))
        blocks.append("End of memorandum.")
    return "\n".join(line.rstrip() for line in blocks).strip() + "\n"


def valid_row_id(row_id):
    if not row_id.startswith("v-"):
        return False
    rest = row_id[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isdigit() or ch == "-" or ("a" <= ch <= "z") or ("A" <= ch <= "Z")):
            return False
    return True


def check_pools():
    pools = []
    pools.extend(TITLES)
    pools.extend(name for name, _hosts in ENGAGEMENTS)
    for _name, hosts in ENGAGEMENTS:
        pools.extend(hosts)
    for a in pools:
        for b in pools:
            if a != b and a in b:
                fail("pool string sits inside another: " + a)
    for cue in ALL_CUES:
        for item in pools:
            if cue in item:
                fail("cue sits inside pool string: " + cue)


def validate(rows):
    seen = set()
    wording = {}
    sevs = set()
    stats = set()
    seen_ids = set()
    for row in rows:
        if "expected" in row or "_cues" not in row:
            fail("bad row keys")
        if set(row) - {"_cues"} != {"id", "sample_no", "input", "facts"}:
            fail("bad row keys")
        if row["sample_no"] != SAMPLE_NO or not valid_row_id(row["id"]) or row["id"] in seen_ids:
            fail("bad row id or sample")
        seen_ids.add(row["id"])
        text = row["input"]
        facts = row["facts"]
        if list(facts) != ["engagement", "findings"] or not isinstance(facts["findings"], list):
            fail("bad facts shape")
        if not isinstance(facts["engagement"], str) or not facts["engagement"].strip():
            fail("blank engagement")
        if not contains_phrase(text, facts["engagement"]):
            fail("engagement missing from input")
        folded = fold_ws(text)
        if folded in seen:
            fail("duplicate input")
        seen.add(folded)
        wording.setdefault(fold_wording(text), []).append(row["id"])
        if not facts["findings"] or len(facts["findings"]) != len(row["_cues"]):
            fail("finding count")
        ids = []
        for f, cue in zip(facts["findings"], row["_cues"]):
            if list(f) != ["id", "host", "title", "severity", "status"]:
                fail("bad finding keys")
            for key in ("id", "host", "title"):
                if not isinstance(f[key], str) or not f[key].strip() or not contains_phrase(text, f[key]):
                    fail("string fact missing: " + key)
            if f["severity"] not in SEVERITIES or f["status"] not in STATUSES:
                fail("bad enum")
            if not contains_phrase(text, cue[0]) or not contains_phrase(text, cue[1]):
                fail("cue missing")
            sevs.add(f["severity"])
            stats.add(f["status"])
            ids.append(f["id"])
        for a in ids:
            for b in ids:
                if a != b and a in b:
                    fail("id prefix collision")
    n = len(rows)
    if n >= 2:
        if len(sevs) < 2 or len(stats) < 2:
            fail("enum variety")
        max_share = max(len(v) for v in wording.values())
        if max_share * 2 > n:
            fail("wording variety")


def build_rows(seed, n):
    stream = Stream(seed)
    rows = []
    for i in range(n):
        phase = stream.uint(6)
        title_shift = stream.uint(len(TITLES))
        tester = TESTERS[stream.uint(len(TESTERS))]
        day = 2 + stream.uint(20)
        distractor = DISTRACTORS[(i + stream.uint(len(DISTRACTORS))) % len(DISTRACTORS)]
        tool = TOOLS[stream.uint(len(TOOLS))]
        findings = build_findings(i, stream, phase, title_shift)
        engagement = engagement_name(i)
        date = f"{day} {MONTHS[i % 10]} 2026"
        text = render(i, engagement, findings, tester, date, distractor, tool)
        facts = {
            "engagement": engagement,
            "findings": [
                {
                    "id": item["id"],
                    "host": item["host"],
                    "title": item["title"],
                    "severity": item["severity"],
                    "status": item["status"],
                }
                for item in findings
            ],
        }
        rows.append({
            "id": f"v-t367-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
            "_cues": [(item["sev_cue"], item["stat_cue"]) for item in findings],
        })
    return rows


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        fail("per-task must be zero or more")
    check_pools()
    rows = build_rows(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        clean = {
            "id": row["id"],
            "sample_no": row["sample_no"],
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(clean, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
