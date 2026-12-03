import argparse
import hashlib
import json

TASK = {"sample_no": 1147, "task_id": "4668"}

NAMES = [
    "Maren Holloway", "Tobias Reyne", "Imogen Calder", "Desmond Okafor",
    "Priya Lindqvist", "Anselm Drury", "Refilwe Madaki", "Osric Penhale",
    "Linnea Varga", "Jonah Ashdown", "Celeste Ruhn", "Caspar Idowu",
]

ID_CUES = {"verified": ["ID verified", "valid ID", "ID checked"],
           "expired": ["ID expired", "expired ID"],
           "missing": ["no ID", "ID missing", "ID not presented"]}
BANK_CUES = {"clears": ["bank verified", "clears", "good funds"],
             "returned": ["returned", "NSF", "bounced"],
             "pending": ["pending", "awaiting bank"]}
CARD_CUES = {"accepted": ["authorized", "accepted", "approved"],
             "declined": ["declined", "rejected"]}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_money(v, n, seed):
    if h(seed, n, "comma") % 2 == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def make_row(seed, n):
    name = pick(NAMES, seed, n, "name")
    id_status = pick(["verified", "expired", "missing"], seed, n, "id")
    bank = pick(["clears", "returned", "pending"], seed, n, "bank")
    card = pick(["accepted", "declined"], seed, n, "card")
    face = 100 * (1 + h(seed, n, "face") % 40)
    req = 50 * (1 + h(seed, n, "req") % 40)
    limit = 100 * (1 + h(seed, n, "lim") % 30)
    if h(seed, n, "edge") % 5 == 0:
        req = limit
    idc = pick(ID_CUES[id_status], seed, n, "idcue")
    bkc = pick(BANK_CUES[bank], seed, n, "bkcue")
    cdc = pick(CARD_CUES[card], seed, n, "cdcue")
    layout = h(seed, n, "layout") % 3
    fm = fmt_money(face, n, seed)
    rm = fmt_money(req, n, seed)
    lm = fmt_money(limit, n, seed)
    if layout == 0:
        text = (f"Cage slip. Patron {name} ({idc}). Check face ${fm}, {bkc}. "
                f"Advance request ${rm}, daily limit remaining ${lm}, card {cdc}.")
    elif layout == 1:
        text = (f"CAGE LOG\nPatron: {name} | Status: {idc}\n"
                f"Check amount ${fm} | Bank: {bkc}\n"
                f"Advance requested ${rm} | Daily remaining ${lm} | Issuer: {cdc}")
    else:
        text = (f"Doc 1 - Patron record: {name}, {idc}.\n"
                f"Doc 2 - Check for ${fm}; {bkc}.\n"
                f"Doc 3 - Advance ${rm} against limit ${lm}; {cdc}.")
    facts = {
        "patron": {"name": name, "id_status": id_status},
        "check": {"face_amount": face, "bank_status": bank},
        "advance": {"requested_amount": req, "daily_limit": limit, "card_status": card},
    }
    return {"id": f"d-s{seed}-t{TASK['sample_no']}-{n:02d}",
            "sample_no": TASK["sample_no"],
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make_row(a.seed, n)))


if __name__ == "__main__":
    main()
