import argparse
import hashlib
import json
import string

STATUSES = ["active", "delivered", "cancelled"]
RIGHTS = ["cleared", "restricted"]

STATUS_CUES = {
    "active": ["active", "in progress", "still open"],
    "delivered": ["delivered", "final approved", "closed out"],
    "cancelled": ["cancelled", "dropped", "killed"],
}

RIGHTS_CUES = {
    "cleared": ["cleared", "licensed for reuse", "studio-owned"],
    "restricted": ["restricted", "client-owned, no reuse", "license limited"],
}

STUDIOS = [
    "Harbor Supply Co",
    "Lantern Row Studio",
    "Northline Creative",
    "Copper Field Design",
    "Moss & Pine Atelier",
    "Blue Harbor Media",
    "Cedar Lane Works",
    "Atlas Print Group",
    "Willow Bay Studio",
    "Stonebridge Creative",
]

FILE_BASES = [
    "Spring_Flyer.AI",
    "Dock_Photo_07.JPG",
    "Logo.final.v2.png",
    "Client_Mark.svg",
    "brochure_layout.INDD",
    "notes.txt",
    "Team Portrait 3.heic",
    "Packaging_Dieline.PDF",
    "Web_Banner.psd",
    "Moodboard_02.jpg",
    "Type_Specimen.otf",
    "Event_Poster.pdf",
    "Product_Render.png",
    "Archive_Index.csv",
    "Photo_Raw_12.CR2",
]

CHECKSUM_CHARS = "0123456789abcdef"


def h_int(seed, n, label, mod):
    d = hashlib.sha256(f"{seed}-{n}-{label}".encode()).digest()
    return int.from_bytes(d[:8], "big") % mod


def h_pick(seq, seed, n, label):
    return seq[h_int(seed, n, label, len(seq))]


def h_date(seed, n, label, lo=2020, hi=2024):
    y = lo + h_int(seed, n, label + "y", hi - lo + 1)
    m = 1 + h_int(seed, n, label + "m", 12)
    d = 1 + h_int(seed, n, label + "d", 28)
    return f"{y:04d}-{m:02d}-{d:02d}"


def h_hex(seed, n, label):
    d = hashlib.sha256(f"{seed}-{n}-{label}".encode()).digest()
    return "".join(CHECKSUM_CHARS[b % 16] for b in d[:6])


def unique_file(base, used):
    if base not in used:
        return base
    if "." in base:
        root, ext = base.rsplit(".", 1)
        ext = "." + ext
    else:
        root, ext = base, ""
    k = 2
    while f"{root}_v{k}{ext}" in used:
        k += 1
    return f"{root}_v{k}{ext}"


def make_case(seed, n):
    studio = h_pick(STUDIOS, seed, n, "studio")
    purge = h_date(seed, n, "purge")
    count = 3 + h_int(seed, n, "count", 4)
    used = set()
    items = []
    for j in range(count):
        base = h_pick(FILE_BASES, seed, n, f"file{j}")
        fn = unique_file(base, used)
        used.add(fn)
        if j > 0 and h_int(seed, n, f"dup{j}", 4) == 0:
            checksum = items[-1]["checksum"]
        else:
            checksum = h_hex(seed, n, f"sum{j}")
        lm = h_date(seed, n, f"mod{j}")
        status = STATUSES[(n + j) % len(STATUSES)]
        rights = RIGHTS[(n + j) % len(RIGHTS)]
        status_cue = h_pick(STATUS_CUES[status], seed, n, f"sc{j}")
        rights_cue = h_pick(RIGHTS_CUES[rights], seed, n, f"rc{j}")
        items.append({
            "file_name": fn,
            "checksum": checksum,
            "last_modified": lm,
            "project_status": status,
            "usage_rights": rights,
            "status_cue": status_cue,
            "rights_cue": rights_cue,
        })
    facts = {
        "studio": studio,
        "purge_before": purge,
        "items": [
            {
                "file_name": it["file_name"],
                "checksum": it["checksum"],
                "last_modified": it["last_modified"],
                "project_status": it["project_status"],
                "usage_rights": it["usage_rights"],
            }
            for it in items
        ],
    }
    return facts, items


def t0(studio, purge, items):
    lines = [
        studio,
        "Archive maintenance log",
        f"purge_before={purge}",
        "file_name,checksum,last_modified,project_status,usage_rights",
    ]
    for it in items:
        lines.append(
            f'"{it["file_name"]}","{it["checksum"]}","{it["last_modified"]}","{it["status_cue"]}","{it["rights_cue"]}"'
        )
    return "\n".join(lines)


def t1(studio, purge, items):
    lines = [
        studio,
        "## Image archive register",
        f"Purge cutoff: {purge}",
        "| File | Checksum | Modified | Project | Reuse |",
        "|---|---|---|---|---|",
    ]
    for it in items:
        lines.append(
            f"| `{it['file_name']}` | `{it['checksum']}` | {it['last_modified']} | {it['status_cue']} | {it['rights_cue']} |"
        )
    return "\n".join(lines)


def t2(studio, purge, items):
    lines = [studio, "ARCHIVE PURGE REVIEW", f"Cutoff date: {purge}"]
    for it in items:
        lines.append(
            f"- {it['file_name']} | checksum {it['checksum']} | modified {it['last_modified']} | project {it['status_cue']} | rights {it['rights_cue']}"
        )
    return "\n".join(lines)


def t3(studio, purge, items):
    lines = [
        studio,
        f"purge_before={purge}",
        "file_name|checksum|last_modified|project_status|usage_rights",
    ]
    for it in items:
        lines.append(
            f"{it['file_name']}|{it['checksum']}|{it['last_modified']}|{it['status_cue']}|{it['rights_cue']}"
        )
    return "\n".join(lines)


def t4(studio, purge, items):
    lines = [
        studio,
        "From: archive desk",
        "Subject: purge list",
        f"Purge before {purge}.",
        "Rows:",
    ]
    for i, it in enumerate(items):
        lines.append(
            f"{i + 1}. {it['file_name']} — checksum {it['checksum']}; last modified {it['last_modified']}; project is {it['status_cue']}; reuse is {it['rights_cue']}."
        )
    return "\n".join(lines)


def t5(studio, purge, items):
    lines = [
        studio,
        "Archive Log",
        f"Purge before\t{purge}",
        "File\tChecksum\tLast modified\tProject status\tUsage rights",
    ]
    for it in items:
        lines.append(
            f"{it['file_name']}\t{it['checksum']}\t{it['last_modified']}\t{it['status_cue']}\t{it['rights_cue']}"
        )
    return "\n".join(lines)


def t6(studio, purge, items):
    lines = [studio, f"purge cutoff {purge}"]
    for i, it in enumerate(items):
        lines.extend([
            f"CARD {i + 1}",
            f"file: {it['file_name']}",
            f"checksum: {it['checksum']}",
            f"modified: {it['last_modified']}",
            f"project: {it['status_cue']}",
            f"reuse: {it['rights_cue']}",
        ])
    return "\n".join(lines)


def t7(studio, purge, items):
    lines = [
        studio,
        "Delivery log",
        f"Purge-before: {purge}",
        "ID | asset | checksum | modified | status | rights",
    ]
    for i, it in enumerate(items):
        lines.append(
            f"{i + 1} | {it['file_name']} | {it['checksum']} | {it['last_modified']} | {it['status_cue']} | {it['rights_cue']}"
        )
    return "\n".join(lines)


def t8(studio, purge, items):
    lines = [
        studio,
        "Work order packet: archive maintenance",
        f"Purge before: {purge}",
        "Line items:",
    ]
    for it in items:
        lines.append(
            f"- Asset: {it['file_name']}; checksum {it['checksum']}; last modified {it['last_modified']}; status {it['status_cue']}; rights {it['rights_cue']}"
        )
    return "\n".join(lines)


def t9(studio, purge, items):
    lines = [studio, f"PURGE BEFORE: {purge}"]
    for i, it in enumerate(items):
        lines.append(
            f"Record {i + 1} :: {it['file_name']} :: checksum={it['checksum']} :: modified={it['last_modified']} :: project={it['status_cue']} :: reuse={it['rights_cue']}"
        )
    return "\n".join(lines)


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts, items = make_case(args.seed, n)
        inp = TEMPLATES[n % len(TEMPLATES)](facts["studio"], facts["purge_before"], items)
        row = {
            "id": f"v-745-{n:02d}",
            "sample_no": 745,
            "input": inp,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
