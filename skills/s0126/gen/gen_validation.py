import argparse
import hashlib
import json

SAMPLE_NO = 126
FIELDS = [
    "cash", "loans", "securities", "other_assets", "deposits", "borrowings",
    "other_liab", "equity", "ii", "ie", "nii", "nie", "count", "dbal",
]
NAMES = [
    "Harborlight Savings Bank",
    "Redmaple Trust",
    "Stoneferry Community Bank",
    "Windham Savings Bank",
    "Copperlane Bank",
    "Fairmeadow Trust",
    "Quietbrook Bank",
    "Elmward Trust",
    "Silvermarsh Bank",
    "Hightower Trust",
    "Lakesend Community Bank",
    "Ironwood Trust",
    "Prairie Gate Bank",
    "Millford Trust",
    "Sandoval Savings Bank",
    "Bluefen Community Bank",
]
STATUSES = ["complete", "exceptions_noted", "incomplete"]
CUES = {
    "complete": ["fully documented", "complete file"],
    "exceptions_noted": ["exceptions noted", "minor exceptions"],
    "incomplete": ["documentation missing", "incomplete file"],
}
CUE_LINES = {
    "fully documented": "The loan documentation review judged the sampled jackets fully documented.",
    "complete file": "The loan documentation review closed the sampled jackets as a complete file.",
    "exceptions noted": "The loan documentation review recorded exceptions noted on the sampled jackets.",
    "minor exceptions": "The loan documentation review recorded minor exceptions on the sampled jackets.",
    "documentation missing": "The loan documentation review found documentation missing from the sampled jackets.",
    "incomplete file": "The loan documentation review judged the sampled jackets an incomplete file.",
}
PERIODS = [
    "spring close", "summer close", "autumn close", "winter close",
    "early harvest close", "late harvest close", "opening quarter close",
    "midyear close", "fall harvest close", "year-end close",
]
OFFICES = ["North Desk", "River Desk", "Prairie Desk", "Cedar Desk", "Maple Desk", "Stone Desk"]
VERBS = ["show", "reads", "carries", "posts", "lists", "states", "holds", "reflects", "records", "displays"]
TAILS = [
    "as transcribed from the call report",
    "as scheduled in the board finance packet",
    "as pasted into the examiner field note",
    "as taken from the trial balance",
    "as quoted in the draft supervisory letter",
    "as listed for the closing conference",
    "as attached to the credit-file cover",
    "as entered on the lead sheet",
    "as printed from the exam workbook",
    "as appended to the committee minutes",
]
TITLES = [
    "CALL REPORT TIE-OUT WORKPAPER",
    "BOARD FINANCE PACKET",
    "EXAMINER FIELD NOTE",
    "GENERAL LEDGER TRIAL BALANCE EXCERPT",
    "DRAFT SUPERVISORY LETTER",
    "CLOSING CONFERENCE AGENDA",
    "CREDIT FILE COVER AND FINANCIALS",
    "ASSET AND LIABILITY LEAD SHEET",
    "EXAM WORKBOOK PRINT",
    "ASSET LIABILITY COMMITTEE MINUTES ATTACHMENT",
]
NAME_LINES = [
    "Institution: {name}",
    "Institution named in the charter: {name}",
    "Institution on this note: {name}",
    "Institution on the trial balance: {name}",
    "Institution addressed here: {name}",
    "Institution at the closing: {name}",
    "Institution on the credit-file cover: {name}",
    "Institution on the lead sheet: {name}",
    "Institution in the workbook: {name}",
    "Institution in the minutes: {name}",
]
INTROS = [
    "Scope: review the balance sheet, the operating income and expense accounts, and the loan documentation, then confirm institution assets and liabilities. Captions below are book figures from the general ledger and the credit-file log.",
    "This board packet is how the exam team will review the balance sheet, the operating income and expense accounts, and the loan documentation to confirm institution assets and liabilities.",
    "Field note for the review. Review the balance sheet, the operating income and expense accounts, and the loan documentation pasted below and confirm institution assets and liabilities.",
    "Trial-balance excerpt for the review. Use it to review the balance sheet, the operating income and expense accounts, and the loan documentation and to confirm institution assets and liabilities.",
    "Draft for the board. It sets out the balance sheet, the operating income and expense accounts, and the loan documentation the exam will review to confirm institution assets and liabilities.",
    "Closing agenda for the review. The room will review the balance sheet, the operating income and expense accounts, and the loan documentation to confirm institution assets and liabilities.",
    "Cover sheet for the review. The team will review the attached loan documentation, balance sheet, and operating income and expense accounts to confirm institution assets and liabilities.",
    "Lead sheet for the review. Read each caption to review the balance sheet, the operating income and expense accounts, and the loan documentation and confirm institution assets and liabilities.",
    "Workbook print for the review. The lines let the team review the balance sheet, the operating income and expense accounts, and the loan documentation and confirm institution assets and liabilities.",
    "Attachment to the minutes of the review. The committee met to review the balance sheet, the operating income and expense accounts, and the loan documentation and to confirm institution assets and liabilities.",
]
NOTES = [
    "No adjusting entry is posted in this copy.",
    "Captions are unaudited and come from the books, before exam adjustments.",
    "The paste carries book captions only, with no exam reclass.",
    "This excerpt is the unadjusted ledger.",
    "The letter quotes book captions before any exam entry.",
    "Agenda captions are from the books, not proposed adjustments.",
    "The cover attaches book captions, not an adjusted trial.",
    "Lead-sheet captions are per the general ledger, unadjusted.",
    "The print is the unadjusted workbook.",
    "The attachment is the book, before committee adjustments.",
]
ANCHORS = [
    {
        "cash": "Cash and due-from balances held in the vault and at correspondent banks",
        "loans": "Loans net of allowance, after the credit-loss provision",
        "securities": "Securities at carrying value in the investment portfolio",
        "other_assets": "Other assets, including premises and other real estate",
        "deposits": "Deposits of customers and public depositors",
        "borrowings": "Borrowings under wholesale lines and advances",
        "other_liab": "Other liabilities, including accrued expenses",
        "equity": "Stockholders equity, including capital and surplus",
        "ii": "Interest income earned on loans and investments",
        "ie": "Interest expense incurred on funding",
        "nii": "Noninterest income from fees and service charges",
        "nie": "Noninterest expense for salaries and occupancy",
        "count": "Count of loans with documentation in the sampled loan file",
        "dbal": "Principal of the loans with documentation in the sampled loan file",
    },
    {
        "cash": "Cash on hand together with due-from bank balances",
        "loans": "Loan portfolio stated net of allowance",
        "securities": "Investment securities carried at carrying value",
        "other_assets": "Remaining other assets, premises included",
        "deposits": "Customer deposits booked on the liability side",
        "borrowings": "Borrowings outstanding to wholesale lenders",
        "other_liab": "Remaining other liabilities, accrued items included",
        "equity": "Stockholders equity recorded in the capital accounts",
        "ii": "Interest income posted from earning assets",
        "ie": "Interest expense posted on interest-bearing funding",
        "nii": "Noninterest income posted from fees",
        "nie": "Noninterest expense posted for staff and premises",
        "count": "Number of loans in the sample that carry documentation",
        "dbal": "Principal balance of the loans in the sample that carry documentation",
    },
    {
        "cash": "Ledger caption for cash and due-from balances",
        "loans": "Ledger caption for loans net of allowance",
        "securities": "Ledger caption for securities at carrying value",
        "other_assets": "Ledger caption for other assets",
        "deposits": "Ledger caption for deposits",
        "borrowings": "Ledger caption for borrowings",
        "other_liab": "Ledger caption for other liabilities",
        "equity": "Ledger caption for stockholders equity",
        "ii": "Ledger caption for interest income",
        "ie": "Ledger caption for interest expense",
        "nii": "Ledger caption for noninterest income",
        "nie": "Ledger caption for noninterest expense",
        "count": "Ledger count of loans with documentation in the sample",
        "dbal": "Ledger principal for the loans with documentation in the sample",
    },
    {
        "cash": "Book caption for cash, coin, and due-from depository banks",
        "loans": "Book caption for loans net of allowance",
        "securities": "Book caption for securities held at carrying value",
        "other_assets": "Book caption for every other asset caption combined",
        "deposits": "Book caption for deposit liabilities",
        "borrowings": "Book caption for borrowings still outstanding",
        "other_liab": "Book caption for every other liability caption combined",
        "equity": "Book caption for stockholders equity",
        "ii": "Book caption for interest income during the window",
        "ie": "Book caption for interest expense during the window",
        "nii": "Book caption for noninterest income during the window",
        "nie": "Book caption for noninterest expense during the window",
        "count": "Sample tally of loans with documentation",
        "dbal": "Sample principal tied to loans with documentation",
    },
]
GROUPS = [
    [
        ("Balance sheet asset captions", ["cash", "securities", "loans", "other_assets"]),
        ("Balance sheet liability and capital captions", ["deposits", "other_liab", "borrowings", "equity"]),
        ("Operating income and expense accounts", ["ii", "nii", "ie", "nie"]),
        ("Loan documentation sample", ["count", "dbal"]),
    ],
    [
        ("Loan documentation sample", ["dbal", "count"]),
        ("Operating income and expense accounts", ["nie", "ie", "nii", "ii"]),
        ("Balance sheet capital and liability captions", ["equity", "borrowings", "deposits", "other_liab"]),
        ("Balance sheet asset captions", ["loans", "cash", "other_assets", "securities"]),
    ],
    [
        ("Balance sheet captions in pasted order", ["cash", "deposits", "securities", "borrowings", "loans", "other_liab", "other_assets", "equity"]),
        ("Operating income and expense accounts", ["ie", "ii", "nie", "nii"]),
        ("Loan documentation sample", ["count", "dbal"]),
    ],
    [
        ("Balance sheet asset captions from the ledger", ["securities", "cash", "loans", "other_assets"]),
        ("Balance sheet funding captions from the ledger", ["borrowings", "deposits", "other_liab", "equity"]),
        ("Operating income and expense accounts", ["nii", "nie", "ii", "ie"]),
        ("Loan documentation sample", ["dbal", "count"]),
    ],
    [
        ("Balance sheet assets quoted below", ["other_assets", "loans", "securities", "cash"]),
        ("Balance sheet liabilities and capital quoted below", ["other_liab", "equity", "deposits", "borrowings"]),
        ("Operating income and expense accounts", ["ii", "ie", "nii", "nie"]),
        ("Loan documentation sample", ["count", "dbal"]),
    ],
    [
        ("Operating income and expense accounts", ["ii", "ie", "nie", "nii"]),
        ("Balance sheet asset captions for the agenda", ["cash", "loans", "securities", "other_assets"]),
        ("Balance sheet funding captions for the agenda", ["deposits", "borrowings", "other_liab", "equity"]),
        ("Loan documentation sample", ["dbal", "count"]),
    ],
    [
        ("Loan documentation sample", ["count", "dbal"]),
        ("Balance sheet asset captions on the cover", ["loans", "securities", "cash", "other_assets"]),
        ("Balance sheet funding captions on the cover", ["borrowings", "deposits", "equity", "other_liab"]),
        ("Operating income and expense accounts", ["nie", "nii", "ie", "ii"]),
    ],
    [
        ("Balance sheet captions in lead-sheet order", ["cash", "borrowings", "loans", "deposits", "securities", "equity", "other_assets", "other_liab"]),
        ("Operating income and expense accounts", ["ii", "nie", "ie", "nii"]),
        ("Loan documentation sample", ["count", "dbal"]),
    ],
    [
        ("Balance sheet funding captions from the workbook", ["equity", "other_liab", "borrowings", "deposits"]),
        ("Balance sheet asset captions from the workbook", ["other_assets", "securities", "loans", "cash"]),
        ("Operating income and expense accounts", ["nie", "ie", "nii", "ii"]),
        ("Loan documentation sample", ["dbal", "count"]),
    ],
    [
        ("Balance sheet funding captions in the attachment", ["deposits", "equity", "borrowings", "other_liab"]),
        ("Balance sheet asset captions in the attachment", ["securities", "other_assets", "cash", "loans"]),
        ("Loan documentation sample", ["count", "dbal"]),
        ("Operating income and expense accounts", ["nii", "ii", "nie", "ie"]),
    ],
]


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


def take(seed, index, tag, lo, hi, used):
    span = hi - lo + 1
    start = draw(seed, f"{index}-{tag}") % span
    for step in range(span):
        value = lo + (start + step) % span
        if value not in used:
            used.add(value)
            return value
    raise RuntimeError("range exhausted")


def show_num(value, style, money):
    if not money:
        return str(value)
    sign = "-" if value < 0 else ""
    mag = abs(value)
    if sign:
        body = f"{mag:,}" if style in (1, 2) else str(mag)
        return sign + body
    if style == 0:
        return str(mag)
    if style == 1:
        return f"{mag:,}"
    if style == 2:
        return f"${mag:,}"
    return f"${mag}"


def is_word(ch):
    return bool(ch) and ch.isalnum()


def stated_exact(text, phrase):
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ""
        after = text[at + len(phrase):at + len(phrase) + 1]
        if not is_word(before) and not is_word(after):
            return True
        start = at + 1


def stated_any(text, phrase):
    return stated_exact(text.lower(), phrase.lower())


def bounded_cut(text, value):
    out = []
    start = 0
    while True:
        at = text.find(value, start)
        if at < 0:
            out.append(text[start:])
            return "".join(out)
        before = text[at - 1] if at else ""
        after_pos = at + len(value)
        after = text[after_pos] if after_pos < len(text) else ""
        if not before.isdigit() and not after.isdigit():
            out.append(text[start:at])
            start = after_pos
        else:
            out.append(text[start:at + 1])
            start = at + 1


def binder_label(index):
    n = index + 1
    chars = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(65 + rem))
    return "Binder " + "".join(reversed(chars))


def validate_frames():
    fields = set(FIELDS)
    if not (len(GROUPS) == len(TITLES) == len(TAILS) == len(VERBS) == len(INTROS) == len(NOTES) == len(NAME_LINES) == 10):
        raise RuntimeError("frame tables")
    for anchors in ANCHORS:
        if set(anchors) != fields:
            raise RuntimeError("anchors")
    for groups in GROUPS:
        seen = [key for _header, keys in groups for key in keys]
        if len(seen) != len(fields) or set(seen) != fields:
            raise RuntimeError("frame fields")
        loan = [keys for _header, keys in groups if "count" in keys]
        if len(loan) != 1 or "dbal" not in loan[0]:
            raise RuntimeError("loan group")


def amounts(seed, index):
    used = set()
    mode = (index + draw(seed, "mode-rot")) % 5
    cash = take(seed, index, "cash", 2100000, 2199999, used)
    loans = take(seed, index, "loans", 40000000, 40999999, used)
    securities = take(seed, index, "securities", 8300000, 8399999, used)
    other_assets = take(seed, index, "other-assets", 610000, 619999, used)
    deposits = take(seed, index, "deposits", 36000000, 36999999, used)
    if mode == 2:
        borrowings = 0
        used.add(0)
    else:
        borrowings = take(seed, index, "borrowings", 7400000, 7499999, used)
    other_liabilities = take(seed, index, "other-liab", 520000, 529999, used)
    interest_income = take(seed, index, "ii", 1700000, 1799999, used)
    if mode == 3:
        interest_expense = take(seed, index, "ie", 2600000, 2699999, used)
    else:
        interest_expense = take(seed, index, "ie", 640000, 649999, used)
    noninterest_income = take(seed, index, "nii", 180000, 189999, used)
    if mode == 4:
        noninterest_expense = take(seed, index, "nie", 3200000, 3299999, used)
    else:
        noninterest_expense = take(seed, index, "nie", 910000, 919999, used)
    if mode == 1:
        documented_loans = take(seed, index, "count", 3, 9, used)
    else:
        documented_loans = take(seed, index, "count", 21, 87, used)
    documented_balance = take(seed, index, "dbal", 4500000, 4599999, used)
    if mode == 0:
        used.discard(other_assets)
        base = other_assets
        step = 0
        while True:
            new_oa = base + step
            equity = (cash + loans + securities + new_oa) - (deposits + borrowings + other_liabilities)
            if new_oa not in used and equity not in used and new_oa != equity and new_oa != 0 and equity != 0:
                other_assets = new_oa
                used.add(other_assets)
                used.add(equity)
                break
            step += 1
            if step > 100000:
                raise RuntimeError("tie")
    elif mode == 1:
        equity = -take(seed, index, "deficit", 430000, 479999, used)
    else:
        equity = take(seed, index, "equity", 9200000, 9299999, used)
    nums = [
        cash, loans, securities, other_assets, deposits, borrowings, other_liabilities, equity,
        interest_income, interest_expense, noninterest_income, noninterest_expense,
        documented_loans, documented_balance,
    ]
    if len(nums) != len(set(nums)):
        raise RuntimeError("duplicate number")
    return {
        "cash": cash,
        "loans": loans,
        "securities": securities,
        "other_assets": other_assets,
        "deposits": deposits,
        "borrowings": borrowings,
        "other_liab": other_liabilities,
        "equity": equity,
        "ii": interest_income,
        "ie": interest_expense,
        "nii": noninterest_income,
        "nie": noninterest_expense,
        "count": documented_loans,
        "dbal": documented_balance,
    }


def render(frame, index, display, name, cue):
    office = OFFICES[frame % len(OFFICES)]
    binder = binder_label(index)
    parts = [
        TITLES[frame],
        NAME_LINES[frame].format(name=name),
        f"Office: {office}. {binder}. Window: {PERIODS[frame]}.",
        INTROS[frame],
        NOTES[frame],
        "",
    ]
    anchors = ANCHORS[frame % len(ANCHORS)]
    verb = VERBS[frame]
    for header, keys in GROUPS[frame]:
        parts.append(header)
        for key in keys:
            parts.append(f"{anchors[key]} {TAILS[frame]} {verb} {display[key]}.")
        if "count" in keys:
            parts.append(CUE_LINES[cue])
        parts.append("")
    parts.append(f"Field review team, {office}. End of {binder}.")
    return "\n".join(parts).rstrip() + "\n"


def check_text(text, name, cue, display):
    if not stated_exact(text, name):
        raise RuntimeError("name missing")
    if not stated_any(text, cue):
        raise RuntimeError("cue missing")
    for phrases in CUES.values():
        for phrase in phrases:
            if phrase.lower() != cue.lower() and stated_any(text, phrase):
                raise RuntimeError("extra cue")
    scratch = text
    for shown in sorted(set(display.values()), key=len, reverse=True):
        scratch = bounded_cut(scratch, shown)
    if any(ch.isdigit() for ch in scratch):
        raise RuntimeError("stray digit")


def build_row(seed, index):
    frame = index % 10
    values = amounts(seed, index)
    style = (index + draw(seed, "style-rot")) % 4
    display = {key: show_num(values[key], style, key != "count") for key in FIELDS}
    status = STATUSES[(index + draw(seed, "status-rot") % 3) % 3]
    cue = CUES[status][(index + draw(seed, f"{index}-cue")) % 2]
    name = NAMES[draw(seed, f"{index}-name") % len(NAMES)]
    text = render(frame, index, display, name, cue)
    check_text(text, name, cue, display)
    facts = {
        "institution": {"name": name},
        "balance_sheet": {
            "cash": values["cash"],
            "loans_net": values["loans"],
            "securities": values["securities"],
            "other_assets": values["other_assets"],
            "deposits": values["deposits"],
            "borrowings": values["borrowings"],
            "other_liabilities": values["other_liab"],
            "equity": values["equity"],
        },
        "income_statement": {
            "interest_income": values["ii"],
            "interest_expense": values["ie"],
            "noninterest_income": values["nii"],
            "noninterest_expense": values["nie"],
        },
        "loan_file": {
            "documented_loans": values["count"],
            "documented_balance": values["dbal"],
            "review_status": status,
        },
    }
    return {"id": f"v-t126-{index:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    validate_frames()
    seen = set()
    for index in range(args.per_task):
        row = build_row(args.seed, index)
        folded = " ".join(row["input"].split()).lower()
        if folded in seen:
            raise RuntimeError("duplicate input")
        seen.add(folded)
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
