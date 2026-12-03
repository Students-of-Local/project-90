"""Blind validation cases for loss-prevention exception and drawer review."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 68

STORES = [
    "Cedar Wharf Market",
    "Linden Avenue Hardware",
    "South Pier Outfitters",
    "Bright Hollow Grocery",
    "Red Clay Feed",
    "Oak Bend Pharmacy",
    "River Glass General",
    "Pine Notch Supply",
    "West Lantern Books",
    "Copper Kettle Home",
    "Millrace Sporting",
    "Fairground Florist",
    "Stonebridge Dry Goods",
    "Yellow Barn Grocery",
    "North Current Outfitters",
    "Blue Heron Hardware",
    "Maple Court Grocery",
    "Iron Lantern Supply",
    "Sand Hill Mercantile",
    "Quiet Brook Pharmacy",
    "Harrow Street Market",
    "Elm Court Hardware",
    "Golden Finch Grocery",
    "Little Bend Supply",
]

BRANCHES = ["North Room", "South Room", "East Room", "West Room", "Annex Room", "Plaza Room"]

CASHIERS = [
    "Hale", "Okoye", "Marquez", "Brennan", "Cho", "Ibarra", "Nguyen", "Petrov",
    "Dalton", "Shah", "Brooks", "Abebe", "Keller", "Fontaine", "Nwosu", "Patel",
]

LANES = ["front", "garden", "express", "seasonal", "pickup", "pharmacy"]
REGS = ["A", "B", "C", "D", "E", "F"]

NOTES = [
    "The safe was locked before the closer left the office.",
    "Camera coverage on the front doors stayed up all evening.",
    "A pallet of paper goods stayed in receiving through the close.",
    "The office clipboard was scanned into the close binder.",
    "Lights on the sales floor were dimmed after the last guest.",
    "The key box was signed back in by the closing lead.",
    "Weather was dry and the lot gates were shut.",
    "The compactor ran before the office was locked.",
    "A delivery of paper towels stayed on the dock.",
    "The alarm was set on the way out.",
    "The office radio was turned off after the count.",
    "Carts were brought in before the doors were pinned.",
]

CLOCKS = [
    "ten fifteen", "nine forty", "eight twenty", "seven thirty",
    "six fifty", "eleven ten", "five forty five", "four twenty",
]

TYPE_CUES = {
    "void": ["VOID", "voided sale"],
    "refund": ["REFUND", "refunded"],
    "discount": ["DISCOUNT", "manual discount"],
    "price_override": ["PRICE OVERRIDE", "price overridden"],
}
APPR_CUES = {
    "manager": ["approved by manager", "MGR APPROVED"],
    "none": ["NO APPROVAL", "not approved"],
    "self": ["cashier self-approved", "SELF-APPROVED"],
}
LIMIT_ORDERS = [
    ["void", "refund", "discount", "price_override"],
    ["refund", "price_override", "void", "discount"],
    ["discount", "void", "price_override", "refund"],
    ["price_override", "discount", "refund", "void"],
    ["void", "discount", "refund", "price_override"],
    ["refund", "void", "price_override", "discount"],
    ["discount", "price_override", "void", "refund"],
    ["price_override", "refund", "discount", "void"],
    ["void", "price_override", "discount", "refund"],
    ["refund", "discount", "void", "price_override"],
]
SPECS = [
    [("void", "over", "none"), ("refund", "at", "none"), ("discount", "under", "self"), ("price_override", "over", "manager")],
    [("refund", "over", "self"), ("void", "under", "manager"), ("discount", "at", "none")],
    [("discount", "under", "none"), ("discount", "over", "none"), ("price_override", "under", "self"), ("refund", "at", "manager")],
    [("void", "over", "manager"), ("refund", "over", "manager"), ("discount", "over", "manager"), ("price_override", "over", "manager")],
    [("void", "over", "self"), ("refund", "over", "self"), ("discount", "over", "none"), ("price_override", "over", "self")],
    [("void", "under", "none"), ("refund", "over", "none")],
    [("price_override", "at", "self"), ("void", "over", "none"), ("refund", "under", "manager"), ("discount", "over", "manager")],
    [("refund", "at", "none"), ("discount", "over_half", "self"), ("void", "under", "none"), ("price_override", "over_half", "manager")],
    [("void", "under", "none"), ("void", "at", "self"), ("void", "over", "manager"), ("refund", "over", "none")],
    [("price_override", "under", "none"), ("refund", "over", "self"), ("void", "at", "manager"), ("discount", "over", "none"), ("refund", "under", "manager")],
]
CASH_MODES = [
    ["inside", "short_esc", "overage", "short_mid"],
    ["edge_tol", "short_esc", "even"],
    ["inside", "edge_tol", "inside"],
    ["inside", "even", "edge_tol"],
    ["even", "short_esc", "overage"],
    ["short_big", "inside"],
    ["short_mid", "overage", "short_esc"],
    ["half_edge", "half_over", "short_mid"],
    ["even", "short_big", "overage"],
    ["inside", "short_esc", "edge_tol", "short_mid"],
]
STYLES = [
    "dollarcomma", "plain", "comma", "dollar", "dollarcomma",
    "plain", "comma", "dollar", "dollarcomma", "plain",
]
SHIFTS = ["Saturday close", "Sunday open", "Thursday night", "Monday midday", "Friday evening"]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        raw = digest(self.seed, self.n)
        self.n += 1
        return int.from_bytes(raw[:8], "big")

    def span(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)


def canon(value):
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        return round(value, 2)
    return int(value)


def from_cents(cents):
    if cents % 100 == 0:
        return cents // 100
    if cents % 50 == 0:
        return cents / 100
    raise RuntimeError("unsupported cents")


def dollars_to_cents(value):
    if isinstance(value, float):
        return int(round(value * 100))
    return int(value) * 100


def fmt_num(value, style):
    value = canon(value)
    neg = value < 0
    mag = -value if neg else value
    if isinstance(mag, int):
        if style == "plain":
            body = str(mag)
        elif style == "comma":
            body = f"{mag:,}"
        elif style == "dollar":
            body = f"{mag}.00"
        else:
            body = f"{mag:,}.00"
    elif style in ("comma", "dollarcomma"):
        body = f"{mag:,.2f}"
    else:
        body = f"{mag:.2f}"
    if style in ("dollar", "dollarcomma"):
        return ("$-" if neg else "$") + body
    if neg:
        return "-" + body
    return body


def take_int(bag, used, lo, hi):
    lo = int(lo)
    hi = int(hi)
    if hi < lo:
        hi = lo
    value = int(bag.span(lo, hi))
    guard = 0
    while value in used:
        value += 1
        guard += 1
        if guard > 20000:
            raise RuntimeError("no free integer")
    used.add(value)
    return value


def amount_for(limit, relation, used):
    if relation == "at":
        return limit
    if relation == "under":
        value = limit - 1
        while value > 0 and canon(value) in used:
            value -= 1
        if value <= 0:
            raise RuntimeError("no under amount")
        used.add(canon(value))
        return value
    if relation == "over":
        value = limit + 1
        while canon(value) in used:
            value += 1
        used.add(canon(value))
        return value
    if relation == "over_half":
        value = limit + 0.5
        while canon(value) in used:
            value += 1
        used.add(canon(value))
        return canon(value)
    raise RuntimeError("relation")


def delta_cents(mode, tol_c, esc_c, bag):
    if mode == "even":
        return 0
    if mode == "inside":
        return 100 if tol_c >= 200 else 0
    if mode == "edge_tol":
        return tol_c
    if mode == "overage":
        return -(tol_c + bag.span(6, 18) * 100)
    if mode == "short_mid":
        if esc_c <= tol_c + 100:
            return esc_c
        low = tol_c + 100
        high = esc_c - 100
        mid = ((low + high) // 2 // 100) * 100
        if mid <= tol_c:
            mid = low
        if mid >= esc_c:
            mid = high
        return mid
    if mode == "short_esc":
        return esc_c
    if mode == "short_big":
        return esc_c + bag.span(12, 30) * 100
    if mode == "half_edge":
        return 50
    if mode == "half_over":
        return -150
    raise RuntimeError("mode")


def place_pair(bag, used, delta_c):
    guess = bag.span(650, 2200)
    for step in range(4000):
        exp_c = (guess + step) * 100
        cnt_c = exp_c - delta_c
        if cnt_c <= 0:
            continue
        exp_v = from_cents(exp_c)
        cnt_v = from_cents(cnt_c)
        exp_key = canon(exp_v)
        cnt_key = canon(cnt_v)
        if exp_key == cnt_key:
            if exp_key not in used:
                used.add(exp_key)
                return exp_v, cnt_v
        elif exp_key not in used and cnt_key not in used:
            used.add(exp_key)
            used.add(cnt_key)
            return exp_v, cnt_v
    raise RuntimeError("drawer")


def fresh_id(bag, prefix, low, seen):
    while True:
        number = low + bag.span(0, 79999)
        ident = f"{prefix}{number}"
        if ident not in seen:
            seen.add(ident)
            return ident


def build_case(bag, index):
    scenario = index % 10
    used = set()
    limits = {}
    for kind in ("void", "refund", "discount", "price_override"):
        limits[kind] = take_int(bag, used, 18, 96)
    if scenario == 4:
        tolerance = 0
        used.add(0)
    elif scenario == 7:
        tolerance = 0.5
        used.add(0.5)
    else:
        tolerance = take_int(bag, used, 1, 8)
    base = int(tolerance)
    escalation = take_int(bag, used, base + 12, base + 80)
    spec = SPECS[scenario]
    rot = index % len(spec)
    spec = spec[rot:] + spec[:rot]
    exceptions = []
    for slot, (kind, relation, approval) in enumerate(spec):
        exceptions.append({
            "kind": kind,
            "approval": approval,
            "amount": amount_for(limits[kind], relation, used),
            "slot": slot,
        })
    tol_c = dollars_to_cents(tolerance)
    esc_c = dollars_to_cents(escalation)
    modes = CASH_MODES[scenario]
    cash_rot = index % len(modes)
    modes = modes[cash_rot:] + modes[:cash_rot]
    cash = []
    for mode in modes:
        delta = delta_cents(mode, tol_c, esc_c, bag)
        expected, counted = place_pair(bag, used, delta)
        cash.append({"expected": expected, "counted": counted})
    seen_ids = set()
    for item in exceptions:
        item["txn_id"] = fresh_id(bag, "TXN-", 200000, seen_ids)
    for item in cash:
        item["drawer_id"] = fresh_id(bag, "DRW-", 400000, seen_ids)
    sku = fresh_id(bag, "SKU-", 700000, seen_ids)
    return {
        "limits": limits,
        "tolerance": tolerance,
        "escalation": escalation,
        "exceptions": exceptions,
        "cash": cash,
        "sku": sku,
    }


def pack_doc(store, index, case, style):
    limits = []
    for kind in LIMIT_ORDERS[index % 10]:
        label = TYPE_CUES[kind][index % 2]
        limits.append((label, fmt_num(case["limits"][kind], style)))
    exceptions = []
    for item in case["exceptions"]:
        exceptions.append({
            "txn_id": item["txn_id"],
            "cue": TYPE_CUES[item["kind"]][(index + item["slot"]) % 2],
            "approval": APPR_CUES[item["approval"]][(index + item["slot"] + 1) % 2],
            "money": fmt_num(item["amount"], style),
            "cashier": CASHIERS[(index * 3 + item["slot"]) % len(CASHIERS)],
            "lane": LANES[(index + item["slot"]) % len(LANES)],
            "reg": REGS[(index + item["slot"]) % len(REGS)],
        })
    drawers = []
    for slot, item in enumerate(case["cash"]):
        drawers.append({
            "drawer_id": item["drawer_id"],
            "expected": fmt_num(item["expected"], style),
            "counted": fmt_num(item["counted"], style),
            "cashier": CASHIERS[(index * 5 + slot + 2) % len(CASHIERS)],
            "reg": REGS[(index + slot + 3) % len(REGS)],
        })
    return {
        "store": store,
        "note": NOTES[index % len(NOTES)],
        "clock": CLOCKS[index % len(CLOCKS)],
        "sku": case["sku"],
        "limits": limits,
        "tol": fmt_num(case["tolerance"], style),
        "esc": fmt_num(case["escalation"], style),
        "exceptions": exceptions,
        "drawers": drawers,
        "shift": SHIFTS[index % len(SHIFTS)],
    }


def render_email(d):
    lines = [
        f"Service-desk mail for the loss prevention lead at {d['store']}",
        f"Shift: {d['shift']}. Doors were locked at {d['clock']}.",
        d["note"],
        f"Receiving cage still holds {d['sku']} and it was not rung on a lane.",
        "",
        "The loss prevention lead reviews the exception journal and the drawer discrepancies against the posted guidelines.",
        "",
        "Cashier authority card",
    ]
    for label, num in d["limits"]:
        lines.append(
            f"The posted cashier card lists a {label} ceiling the weekday crew can finish alone, and that ceiling posts {num}."
        )
    lines.append(f"A drawer difference the lead can leave on the shift log, in either direction, posts {d['tol']}.")
    lines.append(f"A short till that must go to investigation posts {d['esc']}.")
    lines.append("")
    lines.append("Exception journal, register order")
    for row in d["exceptions"]:
        lines.append(
            f"Register {row['reg']} ticket {row['txn_id']} on the {row['lane']} lane was rung by cashier {row['cashier']}. "
            f"The tape reason is {row['cue']}. Dollars on that line post {row['money']}. Journal stamp: {row['approval']}."
        )
    lines.append("")
    lines.append("Drawer count sheet")
    for till in d["drawers"]:
        lines.append(
            f"Drawer {till['drawer_id']} on register {till['reg']} was closed by {till['cashier']}. "
            f"The register tape posts {till['expected']}. Bills and coin in the till post {till['counted']}."
        )
    lines.append("")
    lines.append(f"End of the {d['store']} close mail.")
    return "\n".join(lines) + "\n"


def render_export(d):
    lines = [
        f"POS EXPORT {d['store']} {d['shift']}",
        "Loss prevention checks this front-end exception tape and each till difference for guideline adherence.",
        f"Witness clock {d['clock']}. {d['note']}",
        f"Cage tag {d['sku']} stayed in receiving.",
        "",
        "Stamp | Dollars | Reason | Ticket | Lane | Cashier | Register",
    ]
    for row in d["exceptions"]:
        lines.append(
            f"{row['approval']} | posts {row['money']} | {row['cue']} | {row['txn_id']} | lane {row['lane']} | cashier {row['cashier']} | reg {row['reg']}"
        )
    lines.append("")
    lines.append("Till reconciliation")
    lines.append("Counted | Tape | Drawer | Closer | Register")
    for till in d["drawers"]:
        lines.append(
            f"bills-and-coin post {till['counted']} | tape posts {till['expected']} | {till['drawer_id']} | closer {till['cashier']} | reg {till['reg']}"
        )
    lines.append("")
    lines.append("Posted ceiling schedule")
    for label, num in d["limits"]:
        lines.append(f"{label} | weekday authority | posts {num} | service desk card")
    lines.append(f"Follow-up band either way posts {d['tol']}")
    lines.append(f"Investigation shortage posts {d['esc']}")
    return "\n".join(lines) + "\n"


def render_binder(d):
    lines = [
        f"Close binder, {d['store']}",
        "Use the authority card when checking whether the exception rows and the cash counts stay inside the rules.",
        f"{d['note']} Locked at {d['clock']}.",
        f"Unrelated cage item {d['sku']} is still on the dock.",
        "",
        "Till count, written first",
    ]
    for till in d["drawers"]:
        lines.append(
            f"Count cup for {till['drawer_id']} (register {till['reg']}, closer {till['cashier']}) holds {till['counted']} while the tape reads {till['expected']}."
        )
    lines.append(f"Either-direction band the lead may leave unread on the log reads {d['tol']}.")
    lines.append(f"Short till sent to investigation reads {d['esc']}.")
    lines.append("")
    lines.append("Laminated authority card")
    for label, num in d["limits"]:
        lines.append(f"Authority slip column for {label} reads {num} on the laminated card by the service desk.")
    lines.append("")
    lines.append("Front-end exception tape")
    for row in d["exceptions"]:
        lines.append(
            f"Lane {row['lane']}, cashier {row['cashier']}, register {row['reg']}: ticket {row['txn_id']} reads {row['money']} under reason {row['cue']} with stamp {row['approval']}."
        )
    lines.append(f"Binder returned to {d['store']}.")
    return "\n".join(lines) + "\n"


def render_memo(d):
    lines = [
        f"Store-lead memo, {d['store']}, {d['shift']}",
        "This memo gathers the exception slips and the till counts so adherence to the guidelines can be reviewed.",
        d["note"],
        f"Clock read {d['clock']}. Dock tag {d['sku']} was not part of a lane ring.",
        "",
    ]
    for row in d["exceptions"]:
        lines.append(
            f"Memo line. Cashier {row['cashier']} on register {row['reg']} at the {row['lane']} lane entered ticket {row['txn_id']}. "
            f"Reason on the slip is {row['cue']}. The line marks {row['money']}. Stamp on the slip is {row['approval']}."
        )
    lines.append("")
    for label, num in d["limits"]:
        lines.append(f"Guideline cell {label} marks {num} for a cashier working without a lead signature.")
    lines.append(f"Shift-log band, either direction, marks {d['tol']}.")
    lines.append(f"Investigation cutoff for a short till marks {d['esc']}.")
    lines.append("")
    for till in d["drawers"]:
        lines.append(
            f"Count note for drawer {till['drawer_id']}. Closer {till['cashier']} on register {till['reg']} marks the tape at {till['expected']} and marks the bills and coin at {till['counted']}."
        )
    lines.append(f"Memo filed for {d['store']}.")
    return "\n".join(lines) + "\n"


def render_slip(d):
    lines = [
        f"Policy slip clipped to the journal for {d['store']}",
        "Review the loss prevention exceptions and the cash discrepancies on this slip for adherence.",
        f"{d['shift']} at {d['clock']}. {d['note']}",
        f"Dock leftover {d['sku']}.",
        "",
    ]
    for label, num in d["limits"]:
        lines.append(f"Card row {label} carries {num} as the highest a cashier may finish alone")
    lines.append(f"Unread band either way carries {d['tol']}")
    lines.append(f"Investigation short-till cutoff carries {d['esc']}")
    lines.append("")
    lines.append("Journal rows")
    lines.append("Cashier / Lane / Register / Reason / Ticket / Dollars / Stamp")
    for row in d["exceptions"]:
        lines.append(
            f"{row['cashier']} / {row['lane']} / reg {row['reg']} / {row['cue']} / {row['txn_id']} / carries {row['money']} / {row['approval']}"
        )
    lines.append("")
    lines.append("Count rows")
    for till in d["drawers"]:
        lines.append(
            f"{till['cashier']} counted drawer {till['drawer_id']} on reg {till['reg']}: tape carries {till['expected']}; cup carries {till['counted']}"
        )
    return "\n".join(lines) + "\n"


def render_tills_first(d):
    lines = [
        f"Night audit sheets, {d['store']}",
        "The night lead compares drawer discrepancies and the exception listing with the posted rules.",
        f"{d['note']} Time called {d['clock']}.",
        f"Receiving tag {d['sku']} left in the cage.",
        "",
        "Drawer discrepancies",
    ]
    for till in d["drawers"]:
        lines.append(
            f"Hand count {till['drawer_id']} register {till['reg']} closer {till['cashier']} lists {till['counted']} in the cup and lists {till['expected']} on the tape."
        )
    lines.append(f"No-follow-up band either way lists {d['tol']}")
    lines.append(f"Short till investigation line lists {d['esc']}")
    lines.append("")
    lines.append("Exception listing")
    for row in d["exceptions"]:
        lines.append(
            f"Ticket {row['txn_id']} lists {row['money']} for {row['cue']} by {row['cashier']} on {row['lane']} register {row['reg']} stamp {row['approval']}"
        )
    lines.append("")
    lines.append("Posted rules")
    for label, num in d["limits"]:
        lines.append(f"Posted rule {label} lists {num} before a lead must sign")
    lines.append(f"Sheets back on the hook at {d['store']}.")
    return "\n".join(lines) + "\n"


def render_grid(d):
    lines = [
        f"Grid transcription from the {d['store']} close packet ({d['shift']})",
        "Transcribed so the exception grid and the till grid can be checked for adherence to the guideline grid.",
        d["note"],
        f"Called at {d['clock']}. Cage {d['sku']} not on a ticket.",
        "",
        "Guideline grid",
    ]
    for label, num in d["limits"]:
        lines.append(f"grid {label} ; weekday card ; prints {num} ; alone")
    lines.append(f"band either way prints {d['tol']}")
    lines.append(f"investigation short prints {d['esc']}")
    lines.append("")
    lines.append("Exception grid")
    for row in d["exceptions"]:
        lines.append(
            f"grid {row['txn_id']} ; {row['lane']} ; {row['cashier']} ; reg {row['reg']} ; {row['cue']} ; prints {row['money']} ; {row['approval']}"
        )
    lines.append("")
    lines.append("Till grid")
    for till in d["drawers"]:
        lines.append(
            f"grid {till['drawer_id']} ; reg {till['reg']} ; {till['cashier']} ; tape prints {till['expected']} ; cup prints {till['counted']}"
        )
    return "\n".join(lines) + "\n"


def render_walk(d):
    lines = [
        f"Walk notes for {d['store']} during {d['shift']}.",
        "The walker reviews exception slips and drawer discrepancies together against the guideline card.",
        d["note"],
        f"Walk started at {d['clock']}. Cage label {d['sku']} was still sealed.",
        "",
        "Guideline card in the drawer under the scanner:",
    ]
    for label, num in d["limits"]:
        lines.append(f"Walker copied {label} as prints {num} from the card.")
    lines.append(f"Walker copied the either-direction follow-up band as prints {d['tol']}.")
    lines.append(f"Walker copied the investigation shortage as prints {d['esc']}.")
    lines.append("")
    lines.append("Slips pulled from the spindle, top to bottom:")
    for row in d["exceptions"]:
        lines.append(
            f"Slip {row['txn_id']} reason {row['cue']} cashier {row['cashier']} lane {row['lane']} register {row['reg']} prints {row['money']} stamp {row['approval']}."
        )
    lines.append("")
    lines.append("Drawers opened after the slips:")
    for till in d["drawers"]:
        lines.append(
            f"Opened {till['drawer_id']} with {till['cashier']} on register {till['reg']}. Tape prints {till['expected']}. Cup prints {till['counted']}."
        )
    lines.append(f"Walk notes left in the {d['store']} office.")
    return "\n".join(lines) + "\n"


def render_reverse(d):
    lines = [
        f"District cover sheet turned over for {d['store']}",
        "Adherence review packet: exception stamps first, drawer cups second, authority plaque last.",
        f"{d['shift']}. {d['note']} Call time {d['clock']}.",
        f"Sealed cage piece {d['sku']}.",
        "",
        "Stamps and reasons",
    ]
    for row in d["exceptions"]:
        lines.append(
            f"stamp {row['approval']} || dollars record {row['money']} || reason {row['cue']} || {row['cashier']} || {row['lane']} || reg {row['reg']} || {row['txn_id']}"
        )
    lines.append("")
    lines.append("Cups and tapes")
    for till in d["drawers"]:
        lines.append(
            f"cup records {till['counted']} || tape records {till['expected']} || {till['cashier']} || reg {till['reg']} || {till['drawer_id']}"
        )
    lines.append(f"Either-direction log band records {d['tol']}")
    lines.append(f"Investigation shortage records {d['esc']}")
    lines.append("")
    lines.append("Authority plaque")
    for label, num in d["limits"]:
        lines.append(f"{num} recorded for {label} on the authority plaque")
    lines.append(f"Cover sheet ends for {d['store']}.")
    return "\n".join(lines) + "\n"


def render_ledger(d):
    lines = [
        f"Hand ledger, {d['store']}, {d['shift']}",
        "The ledger is what the loss prevention manager reads when checking exception activity and cash discrepancies for adherence.",
        d["note"],
        f"Entry time {d['clock']}. Not a sale: {d['sku']}.",
        "",
    ]
    for label, num in d["limits"]:
        lines.append(f"Ledger authority {label} states {num} dollars before a lead signature is required")
    lines.append(f"Ledger follow-up band either way states {d['tol']} dollars.")
    lines.append(f"Ledger investigation shortage states {d['esc']} dollars.")
    lines.append("")
    for row in d["exceptions"]:
        lines.append(
            f"Ledger ticket {row['txn_id']} states {row['money']} dollars for {row['cue']} ({row['cashier']}, {row['lane']} lane, register {row['reg']}, {row['approval']})"
        )
    lines.append("")
    for till in d["drawers"]:
        lines.append(
            f"Ledger drawer {till['drawer_id']} states {till['expected']} dollars on the tape and states {till['counted']} dollars in the cup ({till['cashier']}, register {till['reg']})"
        )
    lines.append(f"Ledger closed for {d['store']}.")
    return "\n".join(lines) + "\n"


LAYOUTS = [
    render_email,
    render_export,
    render_binder,
    render_memo,
    render_slip,
    render_tills_first,
    render_grid,
    render_walk,
    render_reverse,
    render_ledger,
]


def store_for(index, count, rotation):
    if count <= len(STORES):
        return STORES[(rotation + index) % len(STORES)]
    base = STORES[index % len(STORES)]
    cycle = index // len(STORES)
    if cycle == 0:
        return base
    return base + " " + BRANCHES[(cycle - 1) % len(BRANCHES)]


def make_rows(seed, count):
    bag = Bag(seed)
    shift = bag.span(0, len(LAYOUTS) - 1)
    rotation = bag.span(0, len(STORES) - 1)
    rows = []
    for index in range(count):
        case = build_case(bag, index)
        slot = (index + shift) % len(LAYOUTS)
        store = store_for(index, count, rotation)
        text = LAYOUTS[slot](pack_doc(store, index, case, STYLES[slot]))
        token = bag.take() & 0xFFFFFFFF
        facts = {
            "store_name": store,
            "limits": {
                "void": case["limits"]["void"],
                "refund": case["limits"]["refund"],
                "discount": case["limits"]["discount"],
                "price_override": case["limits"]["price_override"],
            },
            "cash_tolerance": case["tolerance"],
            "escalation_amount": case["escalation"],
            "exceptions": [
                {
                    "txn_id": item["txn_id"],
                    "exception_type": item["kind"],
                    "amount": item["amount"],
                    "approval": item["approval"],
                }
                for item in case["exceptions"]
            ],
            "cash": [
                {
                    "drawer_id": item["drawer_id"],
                    "expected_cash": item["expected"],
                    "counted_cash": item["counted"],
                }
                for item in case["cash"]
            ],
        }
        rows.append({
            "id": f"v-m68-{index:02d}-{token:08x}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        return 2
    for row in make_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
