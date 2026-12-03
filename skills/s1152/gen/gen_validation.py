import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 1152
TYPES = ("checking", "savings", "money_market")
TYPE_CUE = {"checking": "checking", "savings": "savings", "money_market": "money market"}
FORMS = (
    "Signature card",
    "W-9 form",
    "Beneficiary designation",
    "Identity verification form",
    "Direct deposit form",
    "Wire instruction form",
    "Address card",
    "Backup withholding form",
    "ATM card request form",
    "Safe box entry form",
)
DOCS = (
    "Privacy disclosure",
    "Account agreement",
    "Overdraft disclosure",
    "Funds availability disclosure",
    "Expedited funds disclosure",
    "Electronic banking agreement",
    "Safe deposit agreement",
    "Funds transfer agreement",
    "E-sign disclosure",
    "Account fee agreement",
)
HOLDERS = (
    "Elena Voss",
    "Jonah Prieto",
    "Camille Dufresne",
    "Harun Bekele",
    "Nadia Korhonen",
    "Victor Palmeiro",
    "Aisha Qureshi",
    "Leonhard Vogel",
    "Mei Okada",
    "Soren Lindholm",
    "Petra Novak",
    "Ingrid Solberg",
    "Mateo Alvarado",
    "Ruth Penhaligon",
    "Farid Mansouri",
    "Helen Cho",
    "Oscar Ibanez",
    "Bridget Nwosu",
    "Pavel Horvat",
    "Lina Moreau",
    "Gideon Adler",
    "Yasmin Darwish",
    "Colin Ferris",
    "Anouk Vermeer",
)
BRANCHES = (
    "Maple Court Desk",
    "West Wharf Window",
    "Quarry Lane Desk",
    "Lantern Square",
    "Red Cedar Lobby",
    "Millrace Window",
    "South Pier Desk",
    "Copper Kettle Office",
    "Hilltop Commons",
    "Orchard Street Desk",
    "Glassworks Lobby",
    "Pebble Ford Window",
    "Union Wharf Desk",
    "Blue Lantern Office",
    "Fairground Window",
    "Cobble Yard Desk",
    "Kingfisher Lobby",
    "Low Street Window",
    "Amber Court Desk",
    "North Sluice Office",
)
COLORS = (
    "amber",
    "cobalt",
    "linen",
    "sage",
    "ochre",
    "plum",
    "ivory",
    "slate",
    "pearl",
    "moss",
    "rust",
    "cream",
)
SOURCES = ("payroll", "a gift", "a bonus", "cash wages", "a stipend")
HEADERS = (
    "Jacket contents, in filing order:",
    "Papers clipped behind the worksheet, top to bottom:",
    "Put these papers away in this order:",
    "Enclosures, keep this order:",
    "Enclosure rows, read top to bottom:",
    "Contents of the envelope, as received:",
    "Marked rows for the folder, top to bottom:",
    "Pages for the folder, in this order:",
    "List for the file room, do not reorder:",
    "Sheet B attachments, in this order:",
)
INSTR = (
    "Compile the new account from these separate sheets, enter the account into the computer, and file the papers in the order listed.",
    "Use this worksheet to compile the new account, enter it into the computer, and file the clipped papers.",
    "Compile the new account from the tab and the inside lines, enter it into the computer, and file the jacket in the order above.",
    "Please compile this new account, enter it into the computer today, and file the enclosures in the order below.",
    "Compile the export into one new account, enter that account into the computer, and file the enclosure rows from top to bottom.",
    "Compile the tally into the new account, enter the account into the computer, and file every item below.",
    "Compile each marked row into the new account. Enter the account into the computer. File the marked rows in order.",
    "Compile the handwritten pages into the new account, enter the account into the computer, and file the pages in order.",
    "Compile the new account from this slip, enter it into the computer, and file the list without reordering it.",
    "Compile sheet A and sheet B into the new account. Enter the account into the computer. File the attachments in order.",
)
NOTES = (
    "The coin envelope stays with the teller and is not an account field.",
    "The operator station was left blank on purpose.",
    "The tab was printed before this page was typed.",
    "The morning queue sent this with no extra pages.",
    "The export footer was cut off and held no account fields.",
    "The envelope was open and the coin pouch was separate.",
    "A second identification was seen and not copied onto this sheet.",
    "The margin note was illegible and was not copied.",
    "The liner page is blank.",
    "The two sheets were stapled at the corner.",
)
EXTRAS = (
    "Scanner fed the packet once. A pencil mark in the margin was illegible.",
    "The screen header was already on the glass. The cycle box was left blank.",
    "Hold mail was not requested.",
    "Enrollment box was left blank.",
    "The back page is a blank liner.",
    "A staple was removed before the scan.",
    "The handbook stayed on the shelf.",
    "Copied in ink from the handwritten page.",
    "Walked over with this slip only.",
    "Sheet A was on top when the packet arrived.",
)
JOINTS = (
    "Joint depositor line: blank.",
    "Joint owner box: blank.",
    "Second owner: blank.",
    "Joint party: blank.",
    "Joint owner cell: blank.",
    "Second name on the tally: blank.",
    "Joint row: blank.",
    "Second signer: blank.",
    "Joint line: blank.",
    "Sheet A joint name: blank.",
)
PHONES = (
    "Phone box: blank.",
    "Daytime phone box: blank.",
    "Phone line: blank.",
    "Callback number box: blank.",
    "Phone cell: blank.",
    "Contact phone box: blank.",
    "Phone row: blank.",
    "Phone copied from the page: blank.",
    "Phone on the slip: blank.",
    "Sheet A phone: blank.",
)


def digest_bytes(seed, n):
    block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    data = bytearray(block)
    while len(data) < 160:
        block = hashlib.sha256(block).digest()
        data.extend(block)
    return data


def ranked(pool, data, salt):
    scored = []
    for i, name in enumerate(pool):
        score = data[(salt + 2 * i) % len(data)] * 256 + data[(salt + 2 * i + 1) % len(data)]
        scored.append((score, i, name))
    scored.sort()
    return [item[2] for item in scored]


def cue_for(kind):
    return "form" if kind == "form" else "document"


def conflicts(name, names):
    for prev in names:
        if name in prev or prev in name:
            return True
    return False


def take(pool, kind, count, chosen):
    found = []
    for name in pool:
        if conflicts(name, chosen) or conflicts(name, [item["name"] for item in found]):
            continue
        found.append({"name": name, "kind": kind})
        if len(found) == count:
            return found
    raise RuntimeError("document pool exhausted")


def choose_docs(data, n):
    if n % 6 == 0:
        mode, count = 0, 1
    elif n % 6 == 1:
        mode, count = 1, 1
    elif n % 6 == 2:
        mode, count = 2, 2
    elif n % 6 == 3:
        mode, count = 2, 4
    else:
        mode = (data[0] + n) % 3
        count = 1 + ((data[1] + n) % 4)
        if mode == 2 and count < 2:
            count = 2
    forms = ranked(FORMS, data, 21)
    docs = ranked(DOCS, data, 51)
    if mode == 0:
        return take(forms, "form", count, [])
    if mode == 1:
        return take(docs, "document", count, [])
    start_form = n % 2 == 1
    fi = di = 0
    chosen = []
    while len(chosen) < count:
        use_form = start_form if len(chosen) % 2 == 0 else not start_form
        pool = forms if use_form else docs
        idx = fi if use_form else di
        picked = None
        names = [item["name"] for item in chosen]
        while idx < len(pool):
            name = pool[idx]
            idx += 1
            if conflicts(name, names):
                continue
            picked = name
            break
        if picked is None:
            raise RuntimeError("document pool exhausted")
        if use_form:
            fi = idx
        else:
            di = idx
        chosen.append({"name": picked, "kind": "form" if use_form else "document"})
    return chosen


def account_number(data, n):
    length = 6 + ((data[2] + n) % 5)
    digits = [str(data[10 + i] % 10) for i in range(length)]
    if digits[0] == "0":
        digits[0] = str(1 + (data[3] % 9))
    if n % 5 == 4:
        digits[0] = "0"
    return "".join(digits)


def opened_on(data, n):
    if n % 10 == 8:
        return "2028-02-28"
    if n % 10 == 9:
        return "2024-01-01"
    year = 2024 + (data[4] % 5)
    month = 1 + (data[5] % 12)
    day = 1 + (data[6] % 28)
    return datetime.date(year, month, day).isoformat()


def docblock(docs, layout):
    rows = []
    if layout == 4:
        rows.append("order | paper | mark")
    for i, doc in enumerate(docs, 1):
        name = doc["name"]
        cue = cue_for(doc["kind"])
        if layout == 0:
            line = f"{i}. {name} | {cue}"
        elif layout == 1:
            line = f"Position {i} - {name} - kind of paper: {cue}"
        elif layout == 2:
            line = f"({i}) put {name} down as {cue}"
        elif layout == 3:
            line = f"* {name} [{cue}]"
        elif layout == 4:
            line = f"{i} | {name} | {cue}"
        elif layout == 5:
            line = f"Item {i}: name is {name}; mark is {cue}"
        elif layout == 6:
            line = f"Folder row {i}: {name} || {cue}"
        elif layout == 7:
            line = f"Page {i} is titled {name} and counts as a {cue}."
        elif layout == 8:
            line = f"{i}) {name} => {cue}"
        else:
            line = f"Attachment {i} = {name} = {cue}"
        rows.append(line)
    return "\n".join(rows)


def fields(layout, holder, cue, acct, opened, branch):
    name = (
        f"Depositor legal name: {holder}",
        f"Name to type on the account: {holder}",
        f"Tab name: {holder}",
        f"Customer named in the note: {holder}",
        f"Owner cell: {holder}",
        f"Name printed on the tally: {holder}",
        f"Legal name row: {holder}",
        f"Name copied from the signature line: {holder}",
        f"Account name: {holder}",
        f"Sheet A name: {holder}",
    )[layout]
    loc = (
        f"Service location: {branch}",
        f"Booked at: {branch}",
        f"Place printed on the tab: {branch}",
        f"Location named in the note: {branch}",
        f"Location cell: {branch}",
        f"Window name: {branch}",
        f"Location row: {branch}",
        f"Page heading location: {branch}",
        f"Location to key: {branch}",
        f"Sheet B location: {branch}",
    )[layout]
    date = (
        f"Date booked, as written in the date box: {opened}",
        f"Open date on the application: {opened}",
        f"Inside-sheet date: {opened}",
        f"Date given in the note: {opened}",
        f"Booked cell: {opened}",
        f"Tally date: {opened}",
        f"Date row: {opened}",
        f"Date copied from the top of the page: {opened}",
        f"Date to key: {opened}",
        f"Sheet A date: {opened}",
    )[layout]
    prod = (
        f"Election box that is marked: {cue}",
        f"Only product class ticked on the application: {cue}",
        f"Sticker class: {cue}",
        f"The new account is a {cue} account.",
        f"Column class value: {cue}",
        f"Product box that was ticked: {cue}",
        f"Row for product class shows {cue}",
        f"Handwritten product, copied as {cue}",
        f"Account class to key: {cue}",
        f"Sheet A product: {cue}",
    )[layout]
    num = (
        f"Account-number sticker: {acct}",
        f"Number assigned for keying: {acct}",
        f"Inside-sheet number: {acct}",
        f"Reference digits: {acct}",
        f"Number cell: {acct}",
        f"Tally number: {acct}",
        f"Book number row: {acct}",
        f"Digits copied from the number box: {acct}",
        f"Number to key: {acct}",
        f"Sheet B number: {acct}",
    )[layout]
    return name, loc, date, prod, num


def color_line(layout, color):
    labels = (
        "Strap color",
        "Pencil color",
        "Folder color",
        "Queue color",
        "Batch color",
        "Envelope color",
        "Review color",
        "Ink color",
        "Slip color",
        "Staple color",
    )
    return f"{labels[layout]}: {color}."


def render(layout, holder, cue, acct, opened, branch, docs, color, source):
    docs_part = HEADERS[layout] + "\n" + docblock(docs, layout)
    instr = INSTR[layout]
    tail = [
        f"Source of funds, not keyed: {source}.",
        NOTES[layout],
        EXTRAS[layout],
    ]
    head = [color_line(layout, color), JOINTS[layout], PHONES[layout]]
    if layout == 4:
        parts = [
            "MORNING EXPORT",
            *head,
            "One row from the new account queue. Cells are read from left to right.",
            "booked | number | location | owner | product",
            f"{opened} | {acct} | {branch} | {holder} | {cue}",
            docs_part,
            instr,
            *tail,
        ]
    else:
        name, loc, date, prod, num = fields(layout, holder, cue, acct, opened, branch)
        if layout == 0:
            parts = [
                "MAIL COUNTER PACKET",
                *head,
                instr,
                "The pages came in loose and were sorted into the blocks below.",
                name,
                loc,
                date,
                prod,
                num,
                docs_part,
                *tail,
            ]
        elif layout == 1:
            parts = [
                "KEYING WORKSHEET",
                *head,
                "The application is clipped behind this page and is not retyped here.",
                num,
                prod,
                date,
                name,
                loc,
                docs_part,
                instr,
                *tail,
            ]
        elif layout == 2:
            parts = [
                "JACKET INDEX",
                *head,
                docs_part,
                "The tab and the inside lines were taken from two places.",
                name,
                loc,
                prod,
                date,
                num,
                instr,
                *tail,
            ]
        elif layout == 3:
            parts = [
                "QUEUE NOTE",
                color_line(layout, color),
                "From: new accounts queue",
                "To: computer operator",
                "About: one new account",
                JOINTS[layout],
                PHONES[layout],
                loc,
                name,
                prod,
                num,
                date,
                instr,
                docs_part,
                *tail,
            ]
        elif layout == 5:
            parts = [
                "NIGHT DROP TALLY",
                *head,
                instr,
                "Written after the envelope was emptied.",
                prod,
                name,
                num,
                loc,
                date,
                docs_part,
                *tail,
            ]
        elif layout == 6:
            parts = [
                "CIP REVIEW SHEET",
                *head,
                "Blocks were ticked during review. Only the filled blocks are copied here.",
                date,
                prod,
                docs_part,
                num,
                name,
                loc,
                instr,
                *tail,
            ]
        elif layout == 7:
            parts = [
                "HANDWRITTEN PAGES",
                *head,
                "Transcribed as written, including the blank boxes.",
                name,
                prod,
                date,
                num,
                docs_part,
                loc,
                instr,
                *tail,
            ]
        elif layout == 8:
            parts = [
                "ROUTING SLIP",
                *head,
                "The slip rode with the jacket from the counter to the file room.",
                "No other jacket was in the stack.",
                instr,
                docs_part,
                num,
                date,
                loc,
                prod,
                name,
                *tail,
            ]
        else:
            parts = [
                "TWO SHEET PACKET",
                *head,
                "Sheet A holds the person, the place, and the date. Sheet B holds the rest.",
                loc,
                date,
                name,
                docs_part,
                prod,
                num,
                instr,
                *tail,
            ]
    return "\n".join(parts) + "\n"


def occurs(text, phrase):
    count = 0
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return count
        before = text[at - 1] if at else ""
        end = at + len(phrase)
        after = text[end] if end < len(text) else ""
        if (before == "" or not before.isalnum()) and (after == "" or not after.isalnum()):
            count += 1
        start = at + 1


def require_once(text, phrase, label):
    count = occurs(text, phrase)
    if count != 1:
        raise RuntimeError(label + " count " + str(count))


def build(seed, n):
    data = digest_bytes(seed, n)
    start = hashlib.sha256(f"{seed}-0".encode()).digest()[0] % 3
    account_type = TYPES[(start + n) % 3]
    holder = ranked(HOLDERS, data, 70)[0]
    branch = ranked(BRANCHES, data, 100)[0]
    docs = choose_docs(data, n)
    acct = account_number(data, n)
    opened = opened_on(data, n)
    color = COLORS[data[7] % len(COLORS)]
    source = SOURCES[(data[8] + n) % len(SOURCES)]
    facts = {
        "account_holder": holder,
        "account_type": account_type,
        "account_number": acct,
        "opened_on": opened,
        "branch": branch,
        "documents": docs,
    }
    text = render(
        n % 10,
        holder,
        TYPE_CUE[account_type],
        acct,
        opened,
        branch,
        docs,
        color,
        source,
    )
    if not text.isascii():
        raise RuntimeError("non ascii")
    require_once(text, holder, "holder")
    require_once(text, acct, "acct")
    require_once(text, opened, "opened")
    require_once(text, branch, "branch")
    require_once(text, TYPE_CUE[account_type], "type")
    for doc in docs:
        require_once(text, doc["name"], "doc")
        if occurs(text.lower(), cue_for(doc["kind"])) < 1:
            raise RuntimeError("doc cue")
    tag = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:8]
    return {
        "id": f"v-t4723-{n:02d}-{tag}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
