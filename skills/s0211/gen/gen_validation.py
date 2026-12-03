import argparse
import hashlib
import json
import sys

SAMPLE_NO = 211

PAYEES = [
    "Jonah Pell", "Rita Solano", "Owen Blake", "Nina Foss", "Paul Ike",
    "Vera Moss", "Helen Crowe", "Marc Adel", "Ruth Keller", "Samir Haddad",
    "Lila Brooks", "Chris Pell", "Dana Cho", "Morgan Ellis", "Priya Nair",
    "Jordan Hale",
]
PERILS = [
    "hail", "collision", "water", "theft", "glass", "towing",
    "rental", "medical", "contents", "fire", "wind", "freeze",
]
PLANS = [
    ("submitted", "sent to data processing", ("cents", "whole", "cents")),
    ("pending", "pending", ("whole", "whole")),
    ("pending", "awaiting", ("neg", "whole", "zero", "cents")),
    ("submitted", "submitted", ("whole", "cents", "whole", "cents", "whole")),
    ("submitted", "sent to data processing", ("half",)),
    ("pending", "awaiting", ("cents", "whole", "zero", "cents")),
    ("submitted", "submitted", ("whole", "cents", "neg")),
    ("pending", "pending", ("whole", "cents", "whole", "cents", "whole", "whole")),
    ("submitted", "sent to data processing", ("whole", "half", "cents")),
    ("pending", "awaiting", ("smallneg", "whole", "cents", "whole")),
]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, "big")


def number_from_cents(cents):
    sign = -1 if cents < 0 else 1
    whole, frac = divmod(abs(cents), 100)
    if frac == 0:
        return sign * whole
    return sign * (whole + {25: 0.25, 50: 0.5, 75: 0.75}[frac])


def render_cents(cents):
    whole, frac = divmod(abs(cents), 100)
    body = f"{whole:,}.{frac:02d}"
    if cents < 0:
        return "-" + body
    return body


def propose(bag, kind):
    roll = bag.uint()
    if kind == "zero":
        return 0
    if kind == "smallneg":
        return -500 * ((roll % 8) + 1)
    if kind == "neg":
        dollars = (roll % 280) + 15
        frac = (0, 25, 50, 75)[(roll >> 9) % 4]
        return -(dollars * 100 + frac)
    dollars = (roll % 6800) + 48
    if kind == "whole":
        frac = 0
    elif kind == "half":
        frac = 50
    else:
        frac = (25, 50, 75)[roll % 3]
    return dollars * 100 + frac


def draw(bag, kind, banned):
    if kind == "zero":
        if 0 in banned:
            sys.exit(1)
        banned.add(0)
        return 0
    for _ in range(80):
        cents = propose(bag, kind)
        if cents not in banned and cents != 0:
            banned.add(cents)
            return cents
    for _ in range(10000):
        cents = 100000 + (bag.uint() % 4000000)
        cents = (cents // 25) * 25
        if kind in ("neg", "smallneg"):
            cents = -cents
        if cents not in banned and cents != 0:
            banned.add(cents)
            return cents
    sys.exit(1)


def new_id(bag, used):
    while True:
        number = 1000 + (bag.uint() % 9000)
        rid = "RPT-" + str(number)
        if rid not in used:
            used.add(rid)
            return rid


def take(bag, pool, count):
    items = list(pool)
    chosen = []
    for _ in range(count):
        chosen.append(items.pop(bag.uint() % len(items)))
    return chosen


def schedule(layout, triples):
    lines = []
    for payee, peril, shown in triples:
        if layout == 0:
            lines.append(
                "Claimant " + payee + " paid on " + peril
                + ", indemnity draft " + shown + " dollars, branch copy attached."
            )
        elif layout == 1:
            lines.append(payee + " | " + peril + " | settlement " + shown + " dollars | bordereau row")
        elif layout == 2:
            lines.append(
                "Loss name " + payee + " paid on " + peril
                + "; closing figure " + shown + " dollars; packet line."
            )
        elif layout == 3:
            lines.append(
                "Key claimant " + payee + " paid on " + peril
                + " at " + shown + " dollars on the entry sheet."
            )
        elif layout == 4:
            lines.append(
                "Attachment names " + payee + " paid on " + peril
                + " with figure " + shown + " dollars only."
            )
        elif layout == 5:
            lines.append(
                "Slip row for " + payee + " paid on " + peril
                + " and shows figure " + shown + " dollars today."
            )
        elif layout == 6:
            lines.append(
                "Register " + payee + " paid on " + peril
                + " / figure " + shown + " dollars / branch ink."
            )
        elif layout == 7:
            lines.append(
                "Section line " + payee + " paid on " + peril
                + ", figure " + shown + " dollars, examiner initials beside it."
            )
        elif layout == 8:
            lines.append(
                "Vendor line " + payee + " paid on " + peril
                + ", invoice figure " + shown + " dollars, staple to the report."
            )
        else:
            lines.append(
                "Diary entry " + payee + " paid on " + peril
                + ", figure " + shown + " dollars, note left in the margin."
            )
    return "\n".join(lines)


def assemble(layout, rid, cnt, body, cue):
    count = str(cnt)
    if layout == 0:
        return (
            "INTEROFFICE MEMORANDUM\n"
            "Harbor Mutual Claims, Cedar Bend office\n"
            "To: company's data processing department\n"
            "From: Examiner Jordan Hale\n"
            "Re: payment report prepared for the department\n"
            "\n"
            "Jacket tab shows report identifier " + rid + " in the header block.\n"
            "\n"
            "Courier note on the memo reads: " + cue + ".\n"
            "\n"
            "The roof photo envelope was empty, and the insured called from a neighbor's kitchen. "
            "Key the schedule lines only.\n"
            "\n"
            "Payment schedule\n"
            + body + "\n"
            "\n"
            "After the schedule, the jacket tally reads " + count + " and the typist stopped.\n"
        )
    if layout == 1:
        return (
            "WEEKLY CLAIM BORDEREAU\n"
            "Northline Casualty, Milltown desk\n"
            "\n"
            "Banner on the bordereau carries " + rid + " as the report identifier.\n"
            "\n"
            "The weekly bordereau was prepared for the company's data processing department to key.\n"
            "\n"
            "payee | peril | settlement | sheet mark\n"
            + body + "\n"
            "\n"
            "Foot of the bordereau reads " + count + " once every row above is included.\n"
            "\n"
            "Bordereau footer notation reads: " + cue + ".\n"
            "\n"
            "Hail photos are still promised. Post the bordereau rows only.\n"
        )
    if layout == 2:
        return (
            "CLOSING PACKET LETTER\n"
            "Red Oak Indemnity, examiner file\n"
            "\n"
            "Dear colleagues in the company's data processing department,\n"
            "\n"
            "This closing packet was prepared for your department.\n"
            "Letter close reads: " + cue + ".\n"
            "\n"
            "Police notes were not in the file. Use the closing figures only.\n"
            "\n"
            "Closing figures\n"
            + body + "\n"
            "\n"
            "The letterhead block cites " + rid + " as the report identifier.\n"
            "\n"
            "The closing sheet reads " + count + " where the row total is written in the corner.\n"
        )
    if layout == 3:
        return (
            "DATA ENTRY BATCH COVER\n"
            "Lakeshore Mutual, night keying unit\n"
            "\n"
            "Entry lines\n"
            + body + "\n"
            "\n"
            "Keyers stop when the batch tally reads " + count + " at the foot of the cover.\n"
            "\n"
            "One page of the estimate is faint. Key the entry lines only.\n"
            "\n"
            "Batch stamp reads: " + cue + ".\n"
            "\n"
            "This cover is the report prepared for the company's data processing department.\n"
            "\n"
            "Cover header prints " + rid + " as the report identifier.\n"
        )
    if layout == 4:
        return (
            "From: examiner-desk@briar-county.example\n"
            "To: data-processing@briar-county.example\n"
            "Subject: report identifier " + rid + "\n"
            "\n"
            "This message transmits a report prepared for the company's data processing department.\n"
            "Message flag reads: " + cue + ".\n"
            "\n"
            "The message body reads " + count + " where the attachment length is stated.\n"
            "\n"
            "The diagram was left out. Key the attachment lines only.\n"
            "\n"
            "Attachment lines\n"
            + body + "\n"
        )
    if layout == 5:
        return (
            "Slip disposition reads: " + cue + ".\n"
            "\n"
            "DESK ROUTING SLIP\n"
            "Kane Regional Claims\n"
            "\n"
            "This slip routes a report prepared for the company's data processing department.\n"
            "\n"
            "Slip rows\n"
            + body + "\n"
            "\n"
            "A coffee stain marks the corner. Use the slip rows only.\n"
            "\n"
            "A pencil mark reads " + count + " under the last slip row.\n"
            "\n"
            "Bottom of the slip names report identifier " + rid + ".\n"
        )
    if layout == 6:
        return (
            "First column of the register names report identifier " + rid + ".\n"
            "\n"
            "BRANCH PAYMENT REGISTER\n"
            "Orchard Street Casualty\n"
            "\n"
            "Register rows\n"
            + body + "\n"
            "\n"
            "Register notation reads: " + cue + ".\n"
            "\n"
            "The branch prepared this register as its report for the company's data processing department.\n"
            "\n"
            "Ink at the bottom of the register reads " + count + " for the rows on this page.\n"
            "\n"
            "The courier dropped the packet after lunch. Post the register rows only.\n"
        )
    if layout == 7:
        return (
            "The examiner prepared this transmittal for the company's data processing department.\n"
            "\n"
            "SECTIONED TRANSMITTAL\n"
            "Holly Ridge Claims\n"
            "\n"
            "Section lines\n"
            + body + "\n"
            "\n"
            "Headings were handwritten, then typed. Use the section lines only.\n"
            "\n"
            "Transmittal mark reads: " + cue + ".\n"
            "\n"
            "The transmittal foot reads " + count + " after the last section line.\n"
            "\n"
            "Last section cites report identifier " + rid + ".\n"
        )
    if layout == 8:
        return (
            "VENDOR INVOICE ATTACHMENT\n"
            "Fielding Moss Claims office\n"
            "\n"
            "The vendor stamp is smeared. Key the invoice lines only.\n"
            "\n"
            "Invoice lines\n"
            + body + "\n"
            "\n"
            "Stamp on the invoice cites report identifier " + rid + ".\n"
            "\n"
            "Staff prepared this attachment as part of the report for the company's data processing department.\n"
            "\n"
            "Attachment notation reads: " + cue + ".\n"
            "\n"
            "The staple sheet reads " + count + " beside the invoice words.\n"
        )
    return (
        "EXAMINER DIARY SHEET\n"
        "West Mill Adjusters\n"
        "\n"
        "The diary margin reads " + count + " next to the last entry.\n"
        "\n"
        "Top of the diary cites report identifier " + rid + ".\n"
        "\n"
        "The diary records work to prepare a report for the company's data processing department.\n"
        "\n"
        "Diary lines\n"
        + body + "\n"
        "\n"
        "The examiner dictated this after a rainy site visit. Use the diary lines only.\n"
        "\n"
        "Diary close reads: " + cue + ".\n"
    )


def build(bag, index, used):
    layout = index % 10
    status, cue, kinds = PLANS[layout]
    rid = new_id(bag, used)
    suffix = int(rid[4:])
    banned = {suffix * 100, -suffix * 100, len(kinds) * 100, -len(kinds) * 100}
    cents = [draw(bag, kind, banned) for kind in kinds]
    payees = take(bag, PAYEES, len(kinds))
    perils = take(bag, PERILS, len(kinds))
    triples = []
    for payee, peril, amount in zip(payees, perils, cents):
        triples.append((payee, peril, render_cents(amount)))
    text = assemble(layout, rid, len(kinds), schedule(layout, triples), cue)
    facts = {
        "report_id": rid,
        "claim_count": len(kinds),
        "paid_amounts": [number_from_cents(amount) for amount in cents],
        "status_hint": status,
    }
    return text, facts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    bag = Bag(args.seed)
    used = set()
    seen = set()
    rows = []
    for index in range(args.per_task):
        text, facts = build(bag, index, used)
        folded = " ".join(text.lower().split())
        if folded in seen:
            sys.exit(1)
        seen.add(folded)
        rows.append({
            "id": "v-t211-" + f"{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
