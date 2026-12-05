import argparse
import hashlib
import json


class Rng:
    def __init__(self, tag):
        self.tag = tag
        self.c = 0

    def n(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.tag}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], 'big') % m

    def ri(self, a, b):
        return a + self.n(b - a + 1)

    def ch(self, lst):
        return lst[self.n(len(lst))]

    def chance(self, p):
        return self.n(1000) < int(p * 1000)

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.n(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


ORGS = ["Harbor Supply Co", "Quillon Garden Club", "Brannock Hardware", "Tolliver Dental Group",
        "Marsden Valley Credit Union", "Penhallow Public Library", "Ostrander Bakery",
        "Kestrel Ridge Hiking Club", "Lindqvist Family Dental", "Verrick Auto Care",
        "Alder Creek Community Pool", "Fennimore Bookshop", "Corvane Lighting", "Yarrow Point Dairy"]
KINDS = ["Spring Flyer", "Newsletter", "Menu Insert", "Rate Notice", "Event Program",
         "Trifold Brochure", "Fall Catalog Page", "Membership Mailer", "Window Poster", "Winter Handbill"]

HEADS = ["Spring Clearance Sale", "Grand Opening Weekend", "Winter Hours Notice", "Annual Members Dinner",
         "Meet Our New Dental Team", "Fresh Pasta Tuesdays", "Summer Reading Challenge",
         "Harvest Market Returns", "Community Swim Schedule", "Open House Saturday",
         "Final Notice of Rate Change", "Holiday Concert Program", "Trail Maintenance Day",
         "New Spring Menu", "Back to School Savings", "Neighborhood Clean-Up Day",
         "Season Ticket Renewal", "Fall Tune-Up Special", "Staff Picks for March",
         "Free Seminar on Home Loans"]
MIDS = ["Doors open at 9 and close at 4 on both days",
        "Bring labeled bulbs in paper bags to the side door",
        "Free parking is available behind the library",
        "Sale ends Sunday at all Marlow Street locations",
        "Call the front desk to book a seat before Friday",
        "Free delivery on orders over 200 dollars in town",
        "Volunteers needed for the tea stand and the raffle",
        "Members receive two extra tickets with every order",
        "Rates take effect on the first billing cycle of May",
        "Open daily 8 to 6, closed on public holidays",
        "All proceeds go to the youth sports fund",
        "Gluten free and vegetarian options on request",
        "Register online or at the main counter",
        "Children under 12 enter free with an adult",
        "Please recycle this flyer when you are done",
        "Questions? Ask any member of our friendly staff",
        "Shuttle buses run every 15 minutes from the station",
        "Coffee and light snacks served in the lobby"]
LA = ["Please read this notice carefully before you sign any paperwork",
      "All entries must be handed in at the front office",
      "The committee thanks every volunteer who gave time this season",
      "Orders placed before noon are packed and shipped the same day",
      "Tickets are limited and will be sold on a first come basis",
      "Bring a valid photo card with you when you arrive",
      "New patients are welcome and most insurance plans are accepted",
      "The garden stays open late on Thursdays in summer"]
LB = ["and ask a member of staff if anything is unclear to you",
      "no refunds will be given after the closing date has passed",
      "so please arrange your own transport and arrive early",
      "while stocks last and subject to change without any notice",
      "and the full schedule can be collected at the welcome desk",
      "including parking, ramp access and a quiet room for families",
      "and we look forward to seeing you and your neighbors there",
      "because space is tight and seating is allocated on arrival"]

PAGES = [(612, 792), (595, 842), (396, 612), (420, 595), (612, 1008), (792, 1224), (842, 1191), (504, 720)]

CUES = {
    'new_page': ["NEW PAGE", "starts a new page", "page break before"],
    'flow': ["FLOW", "follows previous", "same page if it fits"],
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "September", "October", "November"]


def fmt(n, comma):
    return f"{n:,}" if comma and n >= 1000 else str(n)


def fit_size(chars, avail, pct):
    return max(1, (avail * 100) // (chars * pct))


def final_size(f, b):
    tw = f['page_width_pt'] - f['margin_left_pt'] - f['margin_right_pt']
    avail = max(1, tw - b['indent_pt'])
    fit = fit_size(b['chars'], avail, f['char_width_pct'])
    if b['requested_size_pt'] <= fit:
        return b['requested_size_pt'], avail
    return max(fit, f['min_size_pt']), avail


def count_pages(f):
    y = f['margin_top_pt']
    page = 1
    first = True
    for b in f['blocks']:
        size, avail = final_size(f, b)
        lines = -(-b['chars'] * size * f['char_width_pct'] // (100 * avail))
        h = lines * (size + f['leading_add_pt'])
        if b['start'] == 'new_page' and not first:
            page += 1
            y = f['margin_top_pt']
        elif y + h > f['page_height_pt'] - f['margin_bottom_pt'] and y > f['margin_top_pt']:
            page += 1
            y = f['margin_top_pt']
        y += h + f['gap_pt']
        first = False
    return page


def build(seed, i, salt):
    r = Rng(f"{seed}-{i}-{salt}")
    want_multi = (i % 2 == 0)
    org = r.ch(ORGS)
    job = org + " " + r.ch(KINDS)
    W, H = r.ch(PAGES)
    mt = r.ch([36, 40, 48, 54, 60, 72])
    mb = r.ch([36, 45, 50, 54, 60, 72])
    ml = r.ch([36, 40, 48, 54, 60, 72])
    mr = ml if r.chance(0.7) else r.ch([36, 40, 48, 54, 60, 72])
    pct = r.ri(44, 58)
    lead = r.ri(2, 6)
    gap = r.ri(4, 14)
    mn = r.ri(8, 16)
    nb = r.ri(6, 9) if want_multi else r.ri(3, 9)
    tw = W - ml - mr
    used = set()
    blocks = []
    for k in range(nb):
        cat = r.ch(['as'] * 7 + ['red'] * 8 + ['min'] * 5)
        indent = r.ch([12, 18, 24, 36]) if r.chance(0.3) else 0
        avail = max(1, tw - indent)
        text = None
        for _ in range(12):
            if cat == 'min':
                t = r.ch(LA) + ", " + r.ch(LB)
            else:
                t = r.ch(HEADS + MIDS)
            if t not in used:
                text = t
                break
        if text is None:
            continue
        used.add(text)
        chars = len(text)
        fit = fit_size(chars, avail, pct)
        if cat == 'as':
            hi = min(fit, 96)
            if hi < mn:
                req = mn
            elif r.chance(0.25):
                req = hi
            else:
                req = r.ri(mn, hi)
        elif cat == 'red':
            if mn <= fit < 100:
                req = fit + r.ri(1, 20)
            else:
                req = mn + r.ri(1, 10)
        else:
            req = mn + r.ri(1, 12)
        if k == 0:
            start = 'new_page' if r.chance(0.15) else 'flow'
        else:
            start = 'new_page' if r.chance(0.22) else 'flow'
        blocks.append({"text": text, "chars": chars, "requested_size_pt": req,
                       "indent_pt": indent, "start": start})
    facts = {
        "job_name": job, "page_width_pt": W, "page_height_pt": H,
        "margin_top_pt": mt, "margin_bottom_pt": mb, "margin_left_pt": ml, "margin_right_pt": mr,
        "char_width_pct": pct, "leading_add_pt": lead, "gap_pt": gap, "min_size_pt": mn,
        "blocks": blocks,
    }
    return facts, r, org, want_multi


def spec_items(r, f, u, comma):
    W = fmt(f['page_width_pt'], comma)
    H = fmt(f['page_height_pt'], comma)
    items = []
    if r.chance(0.5):
        items.append(r.ch(["Trim size (W x H)", "Page size W x H", "Finished page"]) + f": {W} x {H} {u}")
    else:
        items.append(f"Page width: {W} {u}")
        items.append(f"Page height: {H} {u}")
    t, b, l, rr = f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']
    if r.chance(0.5):
        items.append(r.ch(["Margins", "Live-area margins", "Page margins"]) +
                     f": top {t} {u}, bottom {b} {u}, left {l} {u}, right {rr} {u}")
    else:
        items.append(f"Top margin: {t} {u}")
        items.append(f"Bottom margin: {b} {u}")
        items.append(f"Left margin: {l} {u}")
        items.append(f"Right margin: {rr} {u}")
    p = f['char_width_pct']
    lab = r.ch(["Avg character width", "Average char width", "Set width per character"])
    items.append(f"{lab}: {p}% of point size" if r.chance(0.5) else f"{lab}: {p} percent of the type size")
    a = f['leading_add_pt']
    lab = r.ch(["Leading", "Line height"])
    items.append(f"{lab}: type size + {a} {u}" if r.chance(0.5) else f"{lab}: point size plus {a} {u}")
    items.append(r.ch(["Block gap", "Space between blocks", "Gap after each block"]) + f": {f['gap_pt']} {u}")
    m = f['min_size_pt']
    if r.chance(0.5):
        items.append(r.ch(["Minimum size", "Type floor", "Smallest allowed size"]) + f": {m} {u}")
    else:
        items.append(f"No type below {m} {u} on any block")
    return items


def distractors(r, org, comma):
    pool = [
        f"Client: {org}",
        f"Job no.: J-{r.ri(10000, 99999)}",
        f"Quantity: {fmt(r.ri(500, 25000), comma)} copies",
        r.ch(["Stock: 100 lb gloss text", "Stock: 80 lb uncoated", "Stock: 14 pt cover board"]),
        f"Proof due: {r.ri(1, 28)} {r.ch(MONTHS)}",
        r.ch(["Screen: 150 lpi", "Screen: 175 lpi", "Images: 300 dpi"]),
        r.ch(["Output: PDF/X-1a", "Output: plate-ready PDF", "Output: digital proof first"]),
        r.ch(["Colors: 4/4", "Colors: 2/1 black and one spot", "Colors: 1/1 black"]),
    ]
    return r.shuffle(pool)[:r.ri(3, 5)]


def make_cue(r):
    style = r.n(4)

    def cue(start):
        if style < 3:
            return CUES[start][style]
        return CUES[start][r.n(3)]
    return cue


def render_table(r, f, u, comma, name_first, cue, org):
    lines = []
    job = f['job_name']
    if name_first:
        lines.append(f"{job} - PREPRESS JOB TICKET")
    else:
        lines.append("PREPRESS JOB TICKET")
        lines.append(r.ch(["Job", "Title", "Job title"]) + f": {job}")
    lines.extend(r.shuffle(spec_items(r, f, u, comma) + distractors(r, org, comma)))
    lines.append("")
    lines.append("COPY-FIT SHEET")
    cols = r.shuffle(['text', 'chars', 'size', 'indent', 'start'])
    hn = {
        'text': r.ch(["Text", "Copy line"]),
        'chars': r.ch(["Chars", "Char count", "Characters"]),
        'size': r.ch(["Req pt", "Requested size", "Size req (pt)"]),
        'indent': r.ch(["Indent", "Indent (pt)"]),
        'start': r.ch(["Start", "Break", "Page start"]),
    }
    lines.append(" | ".join(["#"] + [hn[c] for c in cols]))
    for k, b in enumerate(f['blocks'], 1):
        cell = {'text': b['text'], 'chars': str(b['chars']), 'size': str(b['requested_size_pt']),
                'indent': str(b['indent_pt']), 'start': cue(b['start'])}
        lines.append(" | ".join([str(k)] + [cell[c] for c in cols]))
    lines.append("")
    lines.append(r.ch(["Note: keep blocks in sheet order.",
                       "Note: client has approved the copy; do not rewrite any line.",
                       "Note: flag anything that cannot be set at the requested size."]))
    return lines


def render_packet(r, f, u, comma, name_first, cue, org):
    job = f['job_name']
    lines = []
    if name_first:
        lines.append(job)
        lines.append("(prepress packet, 4 parts)")
        lines.append("")
    lines.append("=== JOB TICKET ===")
    if not name_first:
        lines.append(r.ch(["Title", "Job", "Job name"]) + f": {job}")
    lines.extend(distractors(r, org, comma))
    lines.append("")
    lines.append("=== TYPE SPEC ===")
    lines.extend(r.shuffle(spec_items(r, f, u, comma)))
    lines.append("")
    lines.append("=== COPY-FIT SHEET ===")
    for k, b in enumerate(f['blocks'], 1):
        lines.append(f"L{k} :: {b['text']} :: {b['chars']} chars :: {b['requested_size_pt']} {u} :: "
                     f"indent {b['indent_pt']} {u} :: {cue(b['start'])}")
    lines.append("")
    lines.append("=== PRODUCTION NOTE ===")
    lines.append(f"Copy approved {r.ri(1, 28)} {r.ch(MONTHS)}. Set in sheet order; a block that will not fit "
                 "its line width at the requested size should be reduced, not rewritten.")
    return lines


def render_prose(r, f, u, comma, name_first, cue, org):
    job = f['job_name']
    W = fmt(f['page_width_pt'], comma)
    H = fmt(f['page_height_pt'], comma)
    p = f['char_width_pct']
    due = f"{r.ri(1, 28)} {r.ch(MONTHS)}"
    if name_first:
        s1 = f"{job} is on the schedule for page make-up and the proof is due {due}."
    else:
        s1 = f"Hi, the page make-up for {job} is on the schedule and the proof is due {due}."
    s1 += f" It is job J-{r.ri(10000, 99999)} for {org}, {fmt(r.ri(500, 25000), comma)} copies on {r.ch(['100 lb gloss text', '80 lb uncoated', '70 lb silk'])}."
    sp = [
        f"The trim page is {W} {u} wide by {H} {u} high.",
        f"Margins are {f['margin_top_pt']} {u} top, {f['margin_bottom_pt']} {u} bottom, "
        f"{f['margin_left_pt']} {u} left and {f['margin_right_pt']} {u} right.",
        (f"Characters average {p}% of the point size in width." if r.chance(0.5)
         else f"The average character is {p} percent of the type size wide."),
        f"Leading is the type size plus {f['leading_add_pt']} {u}.",
        f"Leave {f['gap_pt']} {u} between one block and the next.",
        f"Nothing may be set smaller than {f['min_size_pt']} {u}.",
    ]
    paras = [s1, " ".join(r.shuffle(sp[:2]) + r.shuffle(sp[2:]))]
    sent = []
    for k, b in enumerate(f['blocks'], 1):
        c = cue(b['start'])
        if r.chance(0.5):
            sent.append(f'Block {k} reads "{b["text"]}" ({b["chars"]} chars); the designer wants {b["requested_size_pt"]} {u}, '
                        f'indent {b["indent_pt"]} {u}. Start: {c}.')
        else:
            sent.append(f'For block {k} the copy is "{b["text"]}", {b["chars"]} characters including spaces, '
                        f'requested at {b["requested_size_pt"]} {u} with an indent of {b["indent_pt"]} {u}; '
                        f'the sheet marks it {c}.')
    paras.append("Here is the copy-fit sheet in order. " + " ".join(sent))
    return paras


def make_row(seed, i):
    chosen = None
    for salt in range(30):
        facts, r, org, want_multi = build(seed, i, salt)
        chosen = (facts, r, org)
        if len(facts['blocks']) >= 3 and (not want_multi or count_pages(facts) >= 2):
            break
    facts, r, org = chosen
    u = r.ch(["pt", "pt", "points", "pts"])
    comma = r.chance(0.5)
    name_first = r.chance(0.45)
    cue = make_cue(r)
    layout = (i + seed) % 3
    if layout == 0:
        lines = render_table(r, facts, u, comma, name_first, cue, org)
    elif layout == 1:
        lines = render_prose(r, facts, u, comma, name_first, cue, org)
    else:
        lines = render_packet(r, facts, u, comma, name_first, cue, org)
    if r.chance(0.5):
        lines.append("")
        lines.append(r.ch(["Please enter each block, fit it to the column and give me the final layout.",
                           "Set the pages up from this and send back the layout."]))
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t1374-{i:02d}", "sample_no": 1374, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = make_row(a.seed, i)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row = make_row(a.seed + 1000, i)
            row["id"] = f"d-s{a.seed}-t1374-{i:02d}"
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
