#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1171

DEBIT_CUES = ("debit", "dr", "charge", "withdrawal")
CREDIT_CUES = ("credit", "cr", "deposit", "payment")

FIRST = (
    "Harbor", "Northline", "Cedar", "Maple", "Westfield", "Iron", "Birch",
    "Southwharf", "Pine", "Redwood", "Lakeside", "Quarry", "Stonebridge",
    "Fairview", "Copper", "Ashland", "Meadow", "Orchard", "Lantern", "Bramble",
)
SECOND = (
    "Supply", "Paper", "Route", "Copy", "Filing", "Clerical", "Records",
    "Switchboard", "Billing", "Payables", "Reception", "Stamp", "Mail",
    "Ledger", "Dispatch", "Window", "Stores", "Annex", "Bindery", "Intake",
)
TOKEN = (
    "Alf", "Brig", "Cob", "Dune", "Fern", "Glen", "Holt", "Isle", "Jade",
    "Kite", "Lark", "Moss", "Nile", "Pike", "Quinn", "Reed", "Sage", "Tare",
    "Ulmo", "Vetch",
)
FLOORS = ("Ground floor", "Lower hall", "Upper hall", "Inner bay", "Outer bay")
PLACES = (
    "Benson Annex", "Mill Road Office", "East Clerical Bay", "Civic Center Desk",
    "Depot Window", "Uptown File Room", "Courtyard Admin", "Warehouse Mezzanine",
    "Loading Gate Office", "Third Floor Cage",
)
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
CLERKS = (
    "R Hale", "P Okonkwo", "S Berg", "M Cho", "L Duarte",
    "A Singh", "K Novak", "T Ibrahim", "J Vogel", "C Brennan",
)

# dollar+comma, plain, dollar, comma, dollar+comma, plain, dollar, plain, comma, dollar+comma
MONEY_MODE = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)
DATE_STYLE = (0, 1, 2, 3, 4, 1, 3, 0, 4, 2)
RATE_WORDS = (False, True, False, True, False, True, False, True, False, True)
RATES = (4.5, 10, 2.5, 7.5, 3, 0, 12.5, 6, 1.5, 15)
COUNTS = (4, 2, 5, 3, 6, 2, 4, 3, 5, 3)
OPEN_SPEC = (
    ("pos", 500, 9000, 50),
    ("pos", 1000, 12000, 0),
    ("pos", 20, 400, 25),
    ("neg", 80, 7000, 75),
    ("pos", 8000, 14000, 0),
    ("pos", 200, 5000, 50),
    ("pos", 50, 2500, 25),
    ("zero", 0, 0, 0),
    ("neg", 150, 9000, 50),
    ("pos", 30, 800, 75),
)
SALES_SPEC = (
    ("pos", 20000, 240000, 0),
    ("pos", 15000, 180000, 25),
    ("pos", 40, 900, 0),
    ("pos", 30000, 400000, 50),
    ("pos", 12000, 90000, 75),
    ("pos", 5000, 80000, 0),
    ("pos", 25000, 300000, 25),
    ("pos", 10000, 70000, 0),
    ("zero", 0, 0, 0),
    ("pos", 60, 1200, 50),
)
TX_BANDS = ((4000, 6500), (35, 120), (200, 900), (1000, 3500), (80, 250), (2500, 5000))
TX_REMS = (0, 25, 50, 75)
ORDERS = (
    ("plate", "opening", "journal", "sales", "rate"),
    ("rate", "sales", "plate", "journal", "opening"),
    ("opening", "journal", "sales", "rate", "plate"),
    ("sales", "rate", "opening", "plate", "journal"),
    ("journal", "opening", "sales", "rate", "plate"),
    ("journal", "plate", "opening", "sales", "rate"),
    ("rate", "sales", "journal", "plate", "opening"),
    ("plate", "opening", "journal", "sales", "rate"),
    ("journal", "plate", "sales", "rate", "opening"),
    ("rate", "sales", "journal", "opening", "plate"),
)
PLATE_TITLE = (
    "Account plate",
    "House account",
    "Name on the card",
    "Ledger name",
    "Plate under the file",
    "Account heading",
    "Card name",
    "File card.txt",
    "Account covered",
    "Window account",
)
OPEN_TITLE = (
    "Brought forward box",
    "Open figure box",
    "Starting book box",
    "Balance box",
    "Forward box",
    "Open column",
    "Books at open",
    "Open line",
    "Quarter open box",
    "Prior open box",
)
SALES_TITLE = (
    "Sales blotter",
    "Gross slip",
    "Daybook",
    "Posted sales",
    "Sales register",
    "Blotter slip",
    "Sales slip",
    "File plan.txt gross",
    "Quarter sales",
    "Window daybook",
)
RATE_TITLE = (
    "Commission plan",
    "Plan card",
    "Rate card",
    "Desk plan",
    "Card rate",
    "Agreed plan",
    "Pay plan",
    "File plan.txt rate",
    "House plan",
    "Applied plan",
)
JOUR_TITLE = (
    "Journal register",
    "Activity lines",
    "Book lines",
    "Register rows",
    "Pipe table",
    "Settlement lines",
    "Book rows",
    "File register.csv",
    "Posting lines",
    "Window lines",
)
OPEN_LABEL = (
    "Opening balance",
    "Balance brought forward",
    "Balance at open",
    "Beginning balance",
    "Forward balance",
    "Starting balance",
    "Open balance",
    "Opening balance",
    "Balance carried in",
    "Prior balance",
)
SALES_LABEL = (
    "Gross sales",
    "Sales blotter gross",
    "Daybook gross sales",
    "Posted gross sales",
    "Register gross sales",
    "Blotter gross sales",
    "Slip gross sales",
    "Gross sales",
    "Quarter gross sales",
    "Window gross sales",
)
RATE_LABEL = (
    "Commission rate",
    "Plan commission rate",
    "Commission rate on gross",
    "Desk commission rate",
    "Rate card commission rate",
    "Agreed commission rate",
    "Pay plan commission rate",
    "Schedule commission rate",
    "House commission rate",
    "Applied commission rate",
)
HEAD = (
    "FLOOR LEDGER SLEEVE\nSite: {spot}\nPeriod: {month}\nPreparer: {clerk}\nShift: Morning\nMoney on this sleeve is in dollars.\nStamp the sleeve after the figures are copied onto the recap.",
    "CAGE CLOSE BINDER\nWhere: {spot}\nMonth: {month}\nClerk: {clerk}\nShift: Evening\nBinder money is in dollars.\nThe cage will not take a verbal figure.",
    "DESK RECAP\nOffice: {spot}\nFor: {month}\nFrom: {clerk}\nShift: Morning\nRecap money is in dollars.\nLeave the source sheets in the clip.",
    "BRANCH FOLIO\nBranch spot: {spot}\nFolio month: {month}\nHanded up by: {clerk}\nShift: Evening\nFolio money is in dollars.\nKeep the folio order as clipped.",
    "RECEIVABLES DAY FILE\nFile site: {spot}\nDay file month: {month}\nHolder: {clerk}\nShift: Morning\nDay file money is in dollars.\nThe day file stays with the supervisor until the recap is signed.",
    "COPY ROOM SETTLEMENT\nRoom: {spot}\nSettlement month: {month}\nSettled by: {clerk}\nShift: Evening\nSettlement money is in dollars.\nPut the settlement back on the spindle when the math is done.",
    "MAIL DESK CONTROL\nDesk: {spot}\nControl month: {month}\nController: {clerk}\nShift: Morning\nControl sheet money is in dollars.\nThe control sheet is the book the supervisor foots.",
    "RAW REGISTER WITH CODEBOOK\nPulled at {spot} for {month} by {clerk}.\nShift: Evening\nFigures in the files are in dollars.\nCodebook: card.txt holds the account plate and the opening balance.\nregister.csv holds one book line per row, with the posting date, the entry word, and the dollars.\nplan.txt holds gross sales and the commission rate.\nThe codebook has no figures. The files are the source.",
    "QUARTER CLERK PACKET\nPacket place: {spot}\nLabel month: {month}\nBundled by: {clerk}\nShift: Morning\nPacket money is in dollars.\nThe packet is the only source for the quarter math.",
    "WINDOW SALES CLOSE\nWindow: {spot}\nClose month: {month}\nPreparer: {clerk}\nShift: Evening\nWindow sheet money is in dollars.\nClose the window from the lines on this sheet alone.",
)
FOOT = (
    "Work order: compute balances, totals, and commissions, then file the sleeve.",
    "Supervisor task: compute balances, totals, and commissions from this binder.",
    "Close duty: compute balances, totals, and commissions for the desk.",
    "Folio task: compute balances, totals, and commissions before noon.",
    "Day file task: compute balances, totals, and commissions, then sign the recap.",
    "Settlement task: compute balances, totals, and commissions for the room.",
    "Control task: compute balances, totals, and commissions on this sheet.",
    "From the raw files, compute balances, totals, and commissions.",
    "Quarter task: compute balances, totals, and commissions for the packet.",
    "Window task: compute balances, totals, and commissions from this sheet alone.",
)


class Bag:
    def __init__(self, seed, n):
        self.h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.buf = self.h
        self.i = 0

    def _more(self):
        self.h = hashlib.sha256(self.h).digest()
        self.buf += self.h

    def intval(self, lo, hi):
        span = hi - lo + 1
        while self.i + 4 > len(self.buf):
            self._more()
        v = int.from_bytes(self.buf[self.i:self.i + 4], "big")
        self.i += 4
        return lo + (v % span)

    def pick(self, seq):
        return seq[self.intval(0, len(seq) - 1)]


def styles_for(seed):
    bag = Bag(seed, 1000003)
    order = list(range(10))
    for k in range(9, 0, -1):
        j = bag.intval(0, k)
        order[k], order[j] = order[j], order[k]
    return order


def row_token(i):
    n = i
    parts = []
    while True:
        parts.append(TOKEN[n % len(TOKEN)])
        n //= len(TOKEN)
        if n == 0:
            break
    return " ".join(parts)


def cents_to_num(cents):
    sign = -1 if cents < 0 else 1
    whole, rem = divmod(abs(cents), 100)
    if rem == 0:
        return sign * whole
    text = f"{whole}.{rem:02d}"
    if text.endswith("0"):
        text = text[:-1]
    return sign * float(text)


def fmt_money(cents, mode):
    neg = cents < 0
    whole, rem = divmod(abs(cents), 100)
    if mode in (0, 3, 4, 8, 9):
        num = f"{whole:,}.{rem:02d}"
    else:
        num = f"{whole}.{rem:02d}"
    if neg:
        num = "-" + num
    if mode in (0, 2, 4, 6, 9):
        num = "$" + num
    return num


def fmt_rate(rate, words):
    if rate == int(rate):
        shown = str(int(rate))
    else:
        shown = str(rate)
    if words:
        return shown + " percent"
    return shown + "%"


def as_rate(rate):
    if rate == int(rate):
        return int(rate)
    return rate


def make_date(year, month, day, style):
    if style == 0:
        return f"{year:04d}-{month:02d}-{day:02d}"
    if style == 1:
        return f"{day:02d} {MON[month - 1]} {year}"
    if style == 2:
        return f"{MON[month - 1]} {day:02d}, {year}"
    if style == 3:
        return f"{month:02d}/{day:02d}/{year:04d}"
    return f"{day:02d} {MONTHS[month - 1]} {year}"


def journal_text(style, txns):
    headers = (
        "Posting date    Entry word    Amount",
        "Dated | Dollars | Word",
        "Word    Posting date    Dollars",
        "Dollars    Word    Posting date",
        "Word | Dollars | Posting date",
        "Posting date | Dollars | Word",
        "Dollars .. Word .. Posting date",
        "Posting date, Word, Dollars",
        "Posting date / Word / Dollars",
        "Word // Dollars // Posting date",
    )
    rows = []
    for t in txns:
        d, c, a = t["date"], t["cue"], t["amt"]
        if style == 0:
            rows.append(f"{d}    {c}    {a}")
        elif style == 1:
            rows.append(f"{d} | {a} | {c}")
        elif style == 2:
            rows.append(f"{c}    {d}    {a}")
        elif style == 3:
            rows.append(f"{a}    {c}    {d}")
        elif style == 4:
            rows.append(f"{c} | {a} | {d}")
        elif style == 5:
            rows.append(f"{d} | {a} | {c}")
        elif style == 6:
            rows.append(f"{a} .. {c} .. {d}")
        elif style == 7:
            rows.append(f"{d}, {c}, {a}")
        elif style == 8:
            rows.append(f"{d} / {c} / {a}")
        else:
            rows.append(f"{c} // {a} // {d}")
    return headers[style] + "\n" + "\n".join(rows)


def join_field(style, label, value):
    if style % 3 == 0:
        return label + "\n" + value
    if style % 3 == 1:
        return label + ": " + value
    return label + " " + value


def pick_dollars(bag, lo, hi, ban, used, rem):
    for _ in range(800):
        dollars = bag.intval(lo, hi)
        if dollars in ban or dollars == 0:
            continue
        cents = dollars * 100 + rem
        if cents in used:
            continue
        used.add(cents)
        return cents
    raise RuntimeError("amount space exhausted")


def realize(bag, spec, ban, used):
    kind, lo, hi, rem = spec
    if kind == "zero":
        used.add(0)
        return 0
    cents = pick_dollars(bag, lo, hi, ban, used, rem)
    if kind == "neg":
        return -cents
    return cents


def build_row(seed, i, style):
    bag = Bag(seed, i)
    year = 2026
    month_i = (i % 12) + 1
    count = COUNTS[style]
    day0 = bag.intval(1, 18)
    days = [day0 + j for j in range(count)]
    ban = {year, month_i}
    ban.update(days)
    used = set()
    mode = MONEY_MODE[style]
    open_cents = realize(bag, OPEN_SPEC[style], ban, used)
    sales_cents = realize(bag, SALES_SPEC[style], ban, used)
    rate = RATES[style]
    txns = []
    facts_txns = []
    for j in range(count):
        if style % 2 == 0:
            kind = "debit" if j % 2 == 0 else "credit"
        else:
            kind = "credit" if j % 2 == 0 else "debit"
        cue = (DEBIT_CUES if kind == "debit" else CREDIT_CUES)[(i + j) % 4]
        lo, hi = TX_BANDS[j % len(TX_BANDS)]
        cents = pick_dollars(bag, lo, hi, ban, used, TX_REMS[j % 4])
        date = make_date(year, month_i, days[j], DATE_STYLE[style])
        amt = fmt_money(cents, mode)
        txns.append({"date": date, "cue": cue, "amt": amt})
        facts_txns.append({"date": date, "kind": kind, "amount": cents_to_num(cents)})
    account = bag.pick(FIRST) + " " + bag.pick(SECOND) + " " + row_token(i)
    spot = bag.pick(FLOORS) + ", " + PLACES[style]
    opening_txt = fmt_money(open_cents, mode)
    sales_txt = fmt_money(sales_cents, mode)
    rate_txt = fmt_rate(rate, RATE_WORDS[style])
    blocks = {
        "plate": PLATE_TITLE[style] + "\n" + account,
        "opening": OPEN_TITLE[style] + "\n" + join_field(style, OPEN_LABEL[style], opening_txt),
        "journal": JOUR_TITLE[style] + "\n" + journal_text(style, txns),
        "sales": SALES_TITLE[style] + "\n" + join_field(style, SALES_LABEL[style], sales_txt),
        "rate": RATE_TITLE[style] + "\n" + join_field(style, RATE_LABEL[style], rate_txt),
    }
    head = HEAD[style].format(spot=spot, month=MONTHS[month_i - 1], clerk=CLERKS[style])
    parts = [head]
    for key in ORDERS[style]:
        parts.append(blocks[key])
    parts.append(FOOT[style])
    text = "\n\n".join(parts) + "\n"
    if account not in text or opening_txt not in text or sales_txt not in text or rate_txt not in text:
        raise RuntimeError("missing fact")
    for t in txns:
        if t["date"] not in text or t["cue"] not in text or t["amt"] not in text:
            raise RuntimeError("missing line")
    facts = {
        "account_name": account,
        "opening_balance": cents_to_num(open_cents),
        "transactions": facts_txns,
        "commission_rate_percent": as_rate(rate),
        "sales_total": cents_to_num(sales_cents),
    }
    return {
        "id": f"v-t1171-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def folded(text):
    return " ".join(text.lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    order = styles_for(args.seed)
    rows = []
    seen = set()
    for i in range(args.per_task):
        row = build_row(args.seed, i, order[i % 10])
        key = folded(row["input"])
        if row["id"] in seen or key in seen:
            raise RuntimeError("duplicate case")
        seen.add(row["id"])
        seen.add(key)
        rows.append(row)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
