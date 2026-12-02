import argparse
import hashlib
import json
import sys

BRANCHES = [
    "Maplewood", "Cedar Hollow", "Riverton", "Ashgrove",
    "Fairview", "Brookstone", "Elmhurst", "Westhaven",
]

CLERKS = ["JT", "RM", "AP", "KL", "SD", "BV", "HN", "WC"]

TEMPLATES = 6


def build_pool(seed, i):
    pool = b""
    k = 0
    while len(pool) < 64:
        pool += hashlib.sha256(f"{seed}-{i}-{k}".encode()).digest()
        k += 1
    return pool


def take(pool, off):
    return int.from_bytes(pool[off:off + 4], "big")


def make_input(tpl, v):
    b = v["branch"]
    r = v["ref"]
    dt = v["date"]
    s = v["status"]
    c = v["checkouts"]
    ret = v["returns"]
    ov = v["overdue"]
    rp = v["repair"]
    ln = v["loans"]
    ck = v["clerk"]
    if tpl == 0:
        return (
            f"{b} Branch \u2014 Circulation Desk Log\n"
            f"Ref {r}   Date {dt}\n"
            f"status: {s}\n\n"
            f"Shift activity tally\n"
            f"  checkouts recorded .......... {c}\n"
            f"  returns recorded ............ {ret}\n"
            f"  items marked overdue ........ {ov}\n"
            f"  materials in repair ......... {rp}\n"
            f"  equipment loans ............. {ln}\n\n"
            f"Clerk: {ck}"
        )
    if tpl == 1:
        return (
            f"DAILY CIRCULATION & EQUIPMENT REGISTER\n"
            f"Branch of record: {b}\n"
            f"Register no. {r} / {dt}\n"
            f"Current log status: {s}\n\n"
            f"Line items (count):\n"
            f"- patron checkouts: {c}\n"
            f"- patron returns: {ret}\n"
            f"- overdue items held: {ov}\n"
            f"- items in repair: {rp}\n"
            f"- equipment loans out: {ln}\n"
            f"Prepared by {ck}"
        )
    if tpl == 2:
        return (
            f"HANDOVER NOTE \u2014 {b}\n"
            f"{dt} \u00b7 ref {r}\n"
            f"Log left status: {s}   (desk reopened at 09:00)\n\n"
            f"Numbers for the desk:\n"
            f"checkouts {c} / returns {ret} / overdue {ov}\n"
            f"repair queue {rp} \u00b7 equipment loans {ln}\n"
            f"\u2014 {ck}"
        )
    if tpl == 3:
        return (
            f"Branch Operations Summary \u2014 {b} ({r})\n"
            f"Reporting date {dt}. The circulation log is currently {s}.\n\n"
            f"During the period the desk logged {c} checkouts and {ret} returns.\n"
            f"Overdue items on hand: {ov}. Materials in repair: {rp}.\n"
            f"Equipment loans recorded: {ln}.\n"
            f"Filed by {ck}."
        )
    if tpl == 4:
        return (
            f"CIRCULATION WORKSHEET \u2014 week ending {dt}\n"
            f"Branch: {b}   Sheet {r}\n"
            f"Log status: {s}\n\n"
            f"The desk processed the following this week (see attached register):\n"
            f"   patrons checked out ....... {c} transactions\n"
            f"   patrons returned .......... {ret} transactions\n"
            f"   items now overdue ......... {ov}\n"
            f"   materials at the bindery .. {rp}\n"
            f"   tablets/laptops loaned .... {ln}\n\n"
            f"Reviewed by {ck}"
        )
    return (
        f"MEMO \u2014 circulation desk, {b}\n"
        f"Ref: {r}    Date: {dt}\n\n"
        f"The log for today is marked {s} as of close of shift.\n\n"
        f"Tally sheet attached:\n"
        f"   checkouts ......... {c}\n"
        f"   returns ........... {ret}\n"
        f"   overdue items ..... {ov}\n"
        f"   in repair ......... {rp}\n"
        f"   equipment loans ... {ln}\n\n"
        f"{ck}, Library Technician"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n = args.per_task

    seed_hash = hashlib.sha256(seed.encode()).digest()
    soff = int.from_bytes(seed_hash[:2], "big")
    soff2 = int.from_bytes(seed_hash[2:4], "big")

    out = []
    for i in range(n):
        pool = build_pool(seed, i)
        tpl = (i + soff) % TEMPLATES
        status = "open" if (i + soff2) % 2 == 0 else "closed"
        v = {
            "branch": BRANCHES[take(pool, 0) % len(BRANCHES)],
            "clerk": CLERKS[take(pool, 36) % len(CLERKS)],
            "ref": hashlib.sha256(f"{seed}-{i}-ref".encode()).hexdigest()[:6].upper(),
            "date": "%04d-%02d-%02d" % (
                2024 + take(pool, 4) % 3,
                1 + take(pool, 8) % 12,
                1 + take(pool, 12) % 28,
            ),
            "checkouts": 60 + take(pool, 16) % 341,
            "returns": 50 + take(pool, 20) % 331,
            "overdue": take(pool, 24) % 61,
            "repair": take(pool, 28) % 21,
            "loans": take(pool, 32) % 41,
            "status": status,
        }
        inp = make_input(tpl, v)
        facts = {
            "branch": v["branch"],
            "checkouts": v["checkouts"],
            "returns": v["returns"],
            "overdue_items": v["overdue"],
            "items_in_repair": v["repair"],
            "equipment_loans": v["loans"],
            "status": v["status"],
        }
        row = {
            "id": f"v-s0617-{i:02d}",
            "sample_no": 617,
            "input": inp,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out))
    if out:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
