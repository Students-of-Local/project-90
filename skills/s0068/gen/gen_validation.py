#!/usr/bin/env python3
"""Blind cases: loss-prevention close packets, not labeled fact lists."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 68
NL = chr(10)

STORES = [
    "Harbor Supply Co",
    "Lakeview Pharmacy",
    "Northline Market Inc",
    "Red Oak Grocery",
    "Milltown Outfitters Inc",
    "Bay Street Books",
    "Fieldstone Pharmacy Co",
    "Westbridge Auto Parts",
    "Summit Feed Co",
    "Orchard Lane Market",
    "Plainfield Hardware Inc",
    "Copper Kettle Deli",
    "Brookside Pet Supply",
    "Lantern Hill Goods",
    "Maple Court Liquors",
    "Ironwood Garden Co",
]
CASHIERS = [
    "Alma Ruiz", "Ned Colby", "Priya Shah", "Owen Blake", "Helen Cho",
    "Marcus Hale", "Ruth Keller", "Ivan Petrov", "Cora Nguyen", "Seth Adler",
]
LANES = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K"]
DAYS = [
    "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Monday", "Tuesday", "Wednesday",
]
SHIFTS = [
    "evening close", "midday handoff", "opening count", "late close",
    "Sunday handoff", "holiday close", "midweek close", "early close",
    "night handoff", "weekend open",
]
KIND_CUES = {
    "cash_variance": [
        "cash over/short", "drawer variance", "till variance",
        "cash short", "cash over",
    ],
    "void": ["void", "voided transaction"],
    "refund": ["refund"],
    "price_override": ["price override", "manual price change"],
}
APPROVAL_CUES = {
    "manager": ["manager approved", "mgr override", "approved by manager"],
    "self": ["self-approved", "cashier override"],
    "none": ["no approval", "unapproved", "none"],
    "not_required": ["n/a", "not required"],
}
SPECS = [
    [("cash_variance", "not_required", "eq_tol"), ("void", "none", "eq_appr"), ("refund", "manager", "above_appr")],
    [("price_override", "self", "just_over_appr"), ("cash_variance", "not_required", "between"), ("void", "not_required", "under_appr")],
    [("cash_variance", "not_required", "eq_inv"), ("refund", "none", "eq_appr"), ("cash_variance", "not_required", "above_inv")],
    [("cash_variance", "not_required", "just_over_inv"), ("void", "manager", "above_appr"), ("price_override", "self", "under_appr"), ("refund", "none", "above_appr")],
    [("void", "none", "above_appr"), ("cash_variance", "not_required", "just_under_tol"), ("price_override", "manager", "eq_appr")],
    [("cash_variance", "not_required", "under_tol"), ("cash_variance", "not_required", "above_inv"), ("refund", "self", "under_appr"), ("price_override", "none", "above_appr")],
    [("cash_variance", "not_required", "between"), ("void", "none", "just_over_appr")],
    [("refund", "manager", "above_appr"), ("cash_variance", "not_required", "eq_tol"), ("void", "none", "above_appr"), ("price_override", "self", "eq_appr")],
    [("refund", "manager", "big"), ("cash_variance", "not_required", "under_tol"), ("price_override", "self", "above_appr")],
    [("void", "manager", "under_appr"), ("cash_variance", "not_required", "eq_inv"), ("price_override", "not_required", "under_appr"), ("refund", "none", "above_appr"), ("cash_variance", "not_required", "above_inv"), ("void", "self", "eq_appr")],
]
POLICIES = [
    "Guideline posted for loss prevention. The largest over or short that needs no action is {tol} on this lane, so that size or any smaller difference needs nothing done. A cash difference above {inv} must be investigated. A void, a refund, or a price override above {appr} needs manager approval.",
    "Store manual excerpt. Manager approval is needed when a void, a refund, or a price override is above {appr}. The largest over or short that needs no action is {tol} at close, including every smaller difference. A cash difference above {inv} must be investigated.",
    "Rule card on the office wall. A cash difference above {inv} must be investigated before the books are filed. A void, a refund, or a price override above {appr} needs manager approval. The largest over or short that needs no action is {tol} for the drawer, that size or less.",
    "Banner standard on the packet. A void, a refund, or a price override above {appr} needs manager approval on the slip. A cash difference above {inv} must be investigated. The largest over or short that needs no action is {tol} during close, that size or any smaller one.",
    "Close guide in the cabinet. The largest over or short that needs no action is {tol} for any drawer, counting that size and anything smaller. A void, a refund, or a price override above {appr} needs manager approval. A cash difference above {inv} must be investigated.",
    "Service-desk standard. A cash difference above {inv} must be investigated the same night. The largest over or short that needs no action is {tol}, with smaller differences included. A void, a refund, or a price override above {appr} needs manager approval.",
    "Regional guide. A void, a refund, or a price override above {appr} needs manager approval prior to filing. A cash difference above {inv} must be investigated by the desk. The largest over or short that needs no action is {tol} at the count, and the same is true of any smaller difference.",
    "Lane card. The largest over or short that needs no action is {tol}, and any smaller difference is the same. A cash difference above {inv} must be investigated with the tape attached. A void, a refund, or a price override above {appr} needs manager approval from a salaried lead.",
    "Office copy of the cash standard. A cash difference above {inv} must be investigated and logged. A void, a refund, or a price override above {appr} needs manager approval in the register. The largest over or short that needs no action is {tol}, and the cashier may close on that size or any smaller difference.",
    "Review standard for the store. The largest over or short that needs no action is {tol} on the count sheet, including smaller differences. A void, a refund, or a price override above {appr} needs manager approval before the day is released. A cash difference above {inv} must be investigated.",
]
LINE_FMTS = [
    "{ref} | {cue} | {money} | {approval_cue}",
    "{cue} for {money} on {ref}, sign-off {approval_cue}",
    "{money} on {ref} ({approval_cue}); detail {cue}",
    "{approval_cue} -- {cue} -- {money} -- {ref}",
    "{ref} / {approval_cue} / {money} / {cue}",
    "Slip {ref} showed {cue} totaling {money}, stamp {approval_cue}",
    "{cue} under {ref}; {approval_cue}; {money} owed",
    "{approval_cue} | {money} | {ref} | {cue}",
    "{ref} totaled {money} as {cue} ({approval_cue})",
    "{cue}; {approval_cue}; {ref}; {money} owed",
]
TEMPLATES = [
    "Loss prevention night packet" + NL + "{store}" + NL + "Lane {lane} closed by {cashier} on {day} after the {shift}." + NL + "Packet token {report_id} is stamped on the scan cover." + NL + NL + "{policy}" + NL + NL + "Cash discrepancies are listed with the other exceptions, in slip order." + NL + "{block}" + NL + "The drawer was counted twice. The deposit bag went to the safe.",
    "From {cashier} at {store}" + NL + "Lane {lane}, {day} {shift}." + NL + "Loss prevention packet {report_id}" + NL + NL + "Rows below mix cash discrepancies and other exceptions." + NL + "{block}" + NL + NL + "Guide copied beneath the slip." + NL + "{policy}" + NL + NL + "Deposit bag sealed. Tape is clipped to this note.",
    "Loss prevention worksheet" + NL + "House {store}" + NL + "Cashier {cashier} on lane {lane} for the {day} {shift}." + NL + NL + "Worksheet covers cash discrepancies and the other exceptions." + NL + "{block}" + NL + NL + "Guide printed on the back." + NL + "{policy}" + NL + NL + "Control {report_id} filed with the tape.",
    "Exception log for loss prevention" + NL + "Control {report_id}" + NL + "Lane {lane}, cashier {cashier}, {day} {shift}." + NL + NL + "{policy}" + NL + NL + "Log of cash discrepancies and other exceptions for the close." + NL + "{block}" + NL + NL + "Logged for {store} after the second count. Bag is in the safe.",
    "{store}" + NL + "Loss prevention export {report_id}" + NL + "Lane {lane}. Cashier {cashier}. {day} {shift}." + NL + NL + "Export of cash discrepancies and other exceptions." + NL + "{block}" + NL + NL + "Rules tied to this export follow." + NL + "{policy}" + NL + NL + "Second count matched the tape. Deposit left with the closer.",
    "Loss prevention incident log" + NL + "House {store}" + NL + "Identifier {report_id}" + NL + NL + "Incident rows cover cash discrepancies and other exceptions." + NL + "{block}" + NL + NL + "Rules for the house follow." + NL + "{policy}" + NL + NL + "Prepared by {cashier} on lane {lane} during the {day} {shift}.",
    "Loss prevention fax" + NL + "Origin {store}" + NL + "Origin code {report_id}" + NL + "Lane {lane}, cashier {cashier}, {day} {shift}." + NL + NL + "{policy}" + NL + NL + "Fax body lists cash discrepancies and other exceptions." + NL + "{block}" + NL + NL + "Register tape stays in the store folder. This fax is the desk copy.",
    "Loss prevention close form" + NL + "Site {store}" + NL + "Form key {report_id}" + NL + "Associate {cashier}, lane {lane}, {day} {shift}." + NL + NL + "Form lists cash discrepancies and other exceptions." + NL + "First exception on the tape:" + NL + "{first}" + NL + NL + "{policy}" + NL + NL + "Remaining exception rows:" + NL + "{rest}",
    "Message from {cashier} at {store}, lane {lane}." + NL + "{day} {shift}. Loss prevention note." + NL + NL + "The wall guide reads as follows." + NL + "{policy}" + NL + NL + "Same close, packet {report_id}. Rows cover cash discrepancies and other exceptions from the lane." + NL + "{block}" + NL + NL + "Bag sealed. Cameras stayed on. Tape clipped to the message.",
    "Register dump of exception rows for loss prevention" + NL + "{block}" + NL + NL + "Footnote. Site {store}. Dump {report_id}. Lane {lane}. Cashier {cashier}. {day} {shift}." + NL + "Dump lists cash discrepancies and other exceptions." + NL + "{policy}" + NL + NL + "Second count is in the drawer folder. This dump is what the desk reviews.",
]


def form(cents):
    whole, frac = divmod(cents, 100)
    return str(whole) + "." + str(frac).zfill(2)


def forms_ok(cents):
    two = form(cents)
    return json.dumps(json.loads(two)) == two


POOL = [c for c in range(1001, 10000) if c % 10 != 0 and forms_ok(c)]
POOL_SET = set(POOL)


def money(cents):
    return "$" + form(cents)


def cents_to_num(cents):
    return json.loads(form(cents))


class Bag:
    def __init__(self, seed, row):
        self.seed = seed
        self.k = row * 10000 + 1

    def integer(self, lo, hi):
        digest = hashlib.sha256((self.seed + "-" + str(self.k)).encode()).digest()
        self.k += 1
        return lo + (int.from_bytes(digest, "big") % (hi - lo + 1))


def next_in_pool(cents):
    x = cents + 1
    while x <= 9999:
        if x in POOL_SET:
            return x
        x += 1
    return None


def prev_in_pool(cents):
    x = cents - 1
    while x >= 1001:
        if x in POOL_SET:
            return x
        x -= 1
    return None


def pick_from(bag, pred, taken):
    start = bag.integer(0, len(POOL) - 1)
    n = len(POOL)
    for step in range(n):
        c = POOL[(start + step) % n]
        if c not in taken and pred(c):
            return c
    return None


def take(bag, pred, taken):
    c = pick_from(bag, pred, taken)
    if c is None:
        return None
    taken.append(c)
    return c


def clashes(a, b):
    if a == b:
        return False
    fa, fb = form(a), form(b)
    return fa in fb or fb in fa


def pick_big(bag, taken):
    start = 100001 + bag.integer(0, 200000)
    for step in range(8000):
        c = start + step
        if c > 499999:
            break
        if c % 10 == 0 or not forms_ok(c):
            continue
        if any(clashes(c, s) for s in taken):
            continue
        return c
    return None


def choose_limits(bag, needs, sid):
    taken = []
    if sid == 6:
        tol = take(bag, lambda c: 1500 <= c <= 5500, taken)
        if tol is None:
            return None
        mid = next_in_pool(tol)
        inv = next_in_pool(mid) if mid else None
        if inv is None or not (tol < mid < inv):
            return None
        taken.extend([mid, inv])
        appr = take(bag, lambda c: inv + 300 <= c <= 7800, taken)
        if appr is None:
            return None
        return tol, inv, appr, taken, {"between": mid}
    if "under_tol" in needs or "just_under_tol" in needs:
        tol_lo, tol_hi = 1800, 3200
    else:
        tol_lo, tol_hi = 1001, 4500
    tol = take(bag, lambda c: tol_lo <= c <= tol_hi, taken)
    if tol is None:
        return None
    inv_hi = 7800 if ("above_inv" in needs or "just_over_inv" in needs) else 9200
    inv = take(bag, lambda c: tol + 150 <= c <= inv_hi, taken)
    if inv is None:
        return None
    appr_lo = 2500 if "under_appr" in needs else 1001
    wide = "above_appr" in needs or "just_over_appr" in needs or "big" in needs
    appr_hi = 7200 if wide else 9600
    appr = take(bag, lambda c: appr_lo <= c <= appr_hi, taken)
    if appr is None:
        return None
    return tol, inv, appr, taken, {}


def pick_relation(bag, rel, tol, inv, appr, taken, fixed):
    if rel == "eq_tol":
        return tol
    if rel == "eq_inv":
        return inv
    if rel == "eq_appr":
        return appr
    if rel == "between" and "between" in fixed:
        return fixed["between"]
    if rel == "just_over_appr":
        c = next_in_pool(appr)
    elif rel == "just_over_inv":
        c = next_in_pool(inv)
    elif rel == "just_under_tol":
        c = prev_in_pool(tol)
    elif rel == "under_tol":
        c = pick_from(bag, lambda x: x < tol, taken)
    elif rel == "between":
        c = pick_from(bag, lambda x: tol < x < inv, taken)
    elif rel == "above_inv":
        c = pick_from(bag, lambda x: x > inv, taken)
    elif rel == "under_appr":
        c = pick_from(bag, lambda x: x < appr, taken)
    elif rel == "above_appr":
        c = pick_from(bag, lambda x: x > appr, taken)
    else:
        return None
    if c is None or c in taken:
        return None
    taken.append(c)
    return c


def try_amounts(bag, spec, sid):
    needs = {rel for _, _, rel in spec}
    chosen = choose_limits(bag, needs, sid)
    if chosen is None:
        return None
    tol, inv, appr, taken, fixed = chosen
    amounts = []
    big_at = []
    for rel_i, (_k, _a, rel) in enumerate(spec):
        if rel == "big":
            amounts.append(None)
            big_at.append(rel_i)
            continue
        c = pick_relation(bag, rel, tol, inv, appr, taken, fixed)
        if c is None:
            return None
        amounts.append(c)
    for rel_i in big_at:
        c = pick_big(bag, taken)
        if c is None:
            return None
        taken.append(c)
        amounts[rel_i] = c
    watched = [tol, inv, appr] + amounts
    for i, a in enumerate(watched):
        for b in watched[i + 1:]:
            if clashes(a, b):
                return None
    return tol, inv, appr, amounts


def pick_phrase(bag, options, used):
    fresh = [p for p in options if p not in used]
    pool = fresh or list(options)
    phrase = pool[bag.integer(0, len(pool) - 1)]
    used.add(phrase)
    return phrase


def token_free(value, banned):
    for other in banned:
        if value == other or value in other or other in value:
            return False
    return True


def make_report_id(bag, banned):
    for _ in range(50):
        kind = bag.integer(0, 4)
        if kind == 0:
            rid = "LPX-" + str(bag.integer(10000, 99999))
        elif kind == 1:
            rid = "EXC-" + str(bag.integer(1000, 9999))
        elif kind == 2:
            rid = "LPS-" + str(bag.integer(100000, 999999))
        elif kind == 3:
            rid = "LPR-" + str(bag.integer(100, 999)) + "-" + str(bag.integer(100, 999))
        else:
            rid = "AUD-" + str(bag.integer(10, 99)) + "-" + str(bag.integer(1000, 9999))
        if token_free(rid, banned):
            return rid
    return None


def make_ref(bag, banned):
    for _ in range(60):
        kind = bag.integer(0, 5)
        if kind == 0:
            ref = "R" + str(bag.integer(1, 9)) + "-" + str(bag.integer(1000, 9999))
        elif kind == 1:
            ref = "V-" + str(bag.integer(100, 999))
        elif kind == 2:
            ref = "T" + str(bag.integer(1, 9)) + "-" + str(bag.integer(100, 999))
        elif kind == 3:
            ref = "LN-" + str(bag.integer(1000, 9999))
        elif kind == 4:
            ref = "DR" + str(bag.integer(1, 9)) + "-" + str(bag.integer(100, 999))
        else:
            ref = "P" + str(bag.integer(10, 99)) + "-" + str(bag.integer(100, 999))
        if token_free(ref, banned):
            return ref
    return None


def contains_phrase(text, phrase):
    if not phrase:
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else " "
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else " "
        if (not before.isalnum()) and (not after.isalnum()):
            return True
        start = i + 1


def render(style, store, report_id, policy, entries, cashier, lane):
    lines = [LINE_FMTS[style].format(**e) for e in entries]
    return TEMPLATES[style].format(
        store=store,
        report_id=report_id,
        policy=policy,
        block=NL.join(lines),
        cashier=cashier,
        lane=lane,
        day=DAYS[style],
        shift=SHIFTS[style],
        first=lines[0],
        rest=NL.join(lines[1:]),
    )


def build_row(seed, row, used_stores, used_tokens):
    bag = Bag(seed, row)
    spec = SPECS[row % 10]
    style = row % 10
    for _attempt in range(40):
        built = try_amounts(bag, spec, style)
        if built is None:
            continue
        tol, inv, appr, amount_cents = built
        store = None
        for _ in range(40):
            cand = STORES[bag.integer(0, len(STORES) - 1)]
            if cand not in used_stores:
                store = cand
                break
        if store is None:
            continue
        report_id = make_report_id(bag, used_tokens)
        if report_id is None:
            continue
        local = list(used_tokens)
        local.append(report_id)
        refs = []
        ok = True
        for _entry in spec:
            ref = make_ref(bag, local)
            if ref is None:
                ok = False
                break
            refs.append(ref)
            local.append(ref)
        if not ok:
            continue
        used_phrases = set()
        rendered = []
        fact_entries = []
        cues = []
        for (kind, approval, _rel), cents, ref in zip(spec, amount_cents, refs):
            cue = pick_phrase(bag, KIND_CUES[kind], used_phrases)
            approval_cue = pick_phrase(bag, APPROVAL_CUES[approval], used_phrases)
            rendered.append({"ref": ref, "cue": cue, "money": money(cents), "approval_cue": approval_cue})
            cues.append((cue, approval_cue))
            fact_entries.append({"ref": ref, "kind": kind, "amount": cents_to_num(cents), "approval": approval})
        policy = POLICIES[style].format(tol=money(tol), inv=money(inv), appr=money(appr))
        text = render(style, store, report_id, policy, rendered, CASHIERS[bag.integer(0, 9)], LANES[bag.integer(0, 9)])
        if not contains_phrase(text, store) or not contains_phrase(text, report_id):
            continue
        if any((not contains_phrase(text, cue)) or (not contains_phrase(text, ap)) for cue, ap in cues):
            continue
        nums = [tol, inv, appr] + amount_cents
        if any(not contains_phrase(text, form(c)) for c in nums):
            continue
        pos = -1
        ordered = True
        for ref in refs:
            i = text.find(ref)
            if i <= pos:
                ordered = False
                break
            pos = i
        if not ordered:
            continue
        used_stores.add(store)
        used_tokens.add(report_id)
        used_tokens.update(refs)
        return {
            "id": "v-lp68-" + str(row).zfill(2),
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {
                "store": store,
                "report_id": report_id,
                "cash_tolerance": cents_to_num(tol),
                "investigate_limit": cents_to_num(inv),
                "approval_limit": cents_to_num(appr),
                "entries": fact_entries,
            },
        }
    sys.stderr.write("could not build row " + str(row) + NL)
    sys.exit(1)


def fold_digits(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append("0")
            in_digits = True
            in_space = False
        elif ch.isspace():
            if not in_space:
                out.append(" ")
            in_space = True
            in_digits = False
        else:
            out.append(ch)
            in_digits = False
            in_space = False
    return "".join(out)


def validate(rows, n):
    ids = set()
    folded = set()
    wordings = {}
    kinds = set()
    approvals = set()
    allowed = {"store", "report_id", "cash_tolerance", "investigate_limit", "approval_limit", "entries"}
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            sys.stderr.write("bad keys" + NL)
            sys.exit(1)
        ident = row["id"]
        rest = ident[2:]
        if (
            row["sample_no"] != SAMPLE_NO
            or not ident.startswith("v-")
            or not (1 <= len(rest) <= 40)
            or any((not ch.isalnum()) and ch != "-" for ch in rest)
            or ident in ids
        ):
            sys.stderr.write("bad id" + NL)
            sys.exit(1)
        ids.add(ident)
        text = row["input"]
        key = " ".join(text.lower().split())
        if key in folded:
            sys.stderr.write("duplicate input" + NL)
            sys.exit(1)
        folded.add(key)
        word = fold_digits(text)
        wordings[word] = wordings.get(word, 0) + 1
        facts = row["facts"]
        if set(facts) != allowed or not facts["store"].strip() or not facts["report_id"].strip():
            sys.stderr.write("bad facts" + NL)
            sys.exit(1)
        saw_cash = False
        saw_other = False
        for entry in facts["entries"]:
            if set(entry) != {"ref", "kind", "amount", "approval"}:
                sys.stderr.write("bad entry" + NL)
                sys.exit(1)
            if entry["kind"] not in KIND_CUES or entry["approval"] not in APPROVAL_CUES:
                sys.stderr.write("bad enum" + NL)
                sys.exit(1)
            if not entry["ref"].strip():
                sys.stderr.write("empty ref" + NL)
                sys.exit(1)
            if not any(contains_phrase(text, cue) for cue in KIND_CUES[entry["kind"]]):
                sys.stderr.write("missing kind cue" + NL)
                sys.exit(1)
            if not any(contains_phrase(text, cue) for cue in APPROVAL_CUES[entry["approval"]]):
                sys.stderr.write("missing approval cue" + NL)
                sys.exit(1)
            kinds.add(entry["kind"])
            approvals.add(entry["approval"])
            if entry["kind"] == "cash_variance":
                saw_cash = True
            else:
                saw_other = True
        if not saw_cash or not saw_other:
            sys.stderr.write("narrow row" + NL)
            sys.exit(1)
        low = text.lower()
        if "loss prevention" not in low or "exception" not in low:
            sys.stderr.write("thin document" + NL)
            sys.exit(1)
    if len(kinds) < 4 or len(approvals) < 4:
        sys.stderr.write("enum coverage" + NL)
        sys.exit(1)
    for count in wordings.values():
        if count * 2 > n:
            sys.stderr.write("wording" + NL)
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if len(POOL) < 500:
        sys.stderr.write("number pool too small" + NL)
        sys.exit(1)
    used_stores = set()
    used_tokens = set()
    rows = [build_row(args.seed, i, used_stores, used_tokens) for i in range(args.per_task)]
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main()
