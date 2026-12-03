import argparse
import hashlib
import json


TOPICS = ["federalism", "electoral_systems", "civil_society", "international_security"]

TOPIC_PHRASE = {
    "federalism": "federalism",
    "electoral_systems": "electoral systems",
    "civil_society": "civil society",
    "international_security": "international security",
}

SOURCE_TYPES = [
    "book",
    "journal_article",
    "working_paper",
    "government_report",
    "textbook",
    "news_article",
    "blog_post",
]

SOURCE_CUES = {
    "book": ["monograph", "scholarly book"],
    "journal_article": ["journal article"],
    "working_paper": ["working paper"],
    "government_report": ["government report", "agency report"],
    "textbook": ["textbook", "course text"],
    "news_article": ["newspaper article", "news article"],
    "blog_post": ["blog post"],
}

TITLES = {
    "federalism": [
        "Fiscal Federalism Revisited",
        "Dividing Power: Federal Bargains in Africa",
        "Federal Politics Today",
        "The Architecture of Federal States",
        "Regions, Nations, and the Federal Idea",
        "Intergovernmental Money and Power",
        "Federal Courts and the States",
        "Devolution and Its Discontents",
        "Comparative Federalism: Old and New",
        "The Senate and the Regions",
    ],
    "electoral_systems": [
        "Voting Rules and Party Systems",
        "Electoral Reform in Practice",
        "Counting Votes: A Comparative View",
        "Proportional Representation Debated",
        "Districting and Its Critics",
        "The Mechanics of Majority Rule",
        "Turnout and Electoral Design",
        "Referendums and Ballot Questions",
        "Party Lists and Seat Allocation",
        "Redistricting in the Modern State",
    ],
    "civil_society": [
        "Associations and Trust",
        "Volunteering in Hard Times",
        "Civic Groups Under Pressure",
        "Why Clubs Matter",
        "Charity and the State",
        "Social Capital Reconsidered",
        "Unions, Churches, and Neighborhoods",
        "The Decline of Joining",
        "Protest and Civic Life",
        "Foundations and the Public Good",
    ],
    "international_security": [
        "Alliances Under Strain",
        "Deterrence Reconsidered",
        "Peacekeeping Mandates",
        "War, Peace, and Institutions",
        "The Security Dilemma Today",
        "Sanctions and Their Limits",
        "Nuclear Strategy in Retrospect",
        "Humanitarian Intervention Debated",
        "Intelligence and the State",
        "Arms Control after the Cold War",
    ],
}

SURNAMES = [
    "Okafor", "Lindqvist", "Brandt", "Tran", "de la Vega", "Abara",
    "Nyquist", "Soto", "Baxter", "Hartwell", "Okonkwo", "Vasquez",
    "Lindgren", "Abernathy", "Fairbanks", "Osei", "Marchetti", "Delacroix",
    "Nakamura", "Whitfield", "Castellanos", "Bergstrom", "Kowalski",
    "Ferreira", "Haddad", "Sinclair", "Moreau", "Petrov", "Salinas",
    "Underhill",
]

DEPTS = ["POLS", "GOVT", "PSCI", "INTL", "SOC", "HIST", "POLI", "IRCO"]

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

PLACES = ["northgate", "fielding", "harbor", "westmoor", "carlton", "eastbrook"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.counter = 0
        self.data = b""
        self.i = 0
        self._refill()

    def _refill(self):
        self.data = hashlib.sha256(
            f"{self.seed}-{self.n}-{self.counter}".encode()
        ).digest()
        self.counter += 1
        self.i = 0

    def byte(self):
        if self.i >= len(self.data):
            self._refill()
        b = self.data[self.i]
        self.i += 1
        return b

    def randint(self, lo, hi):
        if hi <= lo:
            return lo
        return lo + self.byte() % (hi - lo + 1)

    def choice(self, seq):
        return seq[self.byte() % len(seq)]


def pick_title(rng, subj, used):
    pool = TITLES[subj]
    avail = [t for t in pool if t not in used]
    if not avail:
        base = rng.choice(pool)
        t = f"{base}: A Reassessment {rng.randint(2, 89)}"
        used.add(t)
        return t
    t = rng.choice(avail)
    used.add(t)
    return t


def pick_surname(rng, used):
    avail = [s for s in SURNAMES if s not in used]
    if not avail:
        s = rng.choice(SURNAMES)
        used.add(s)
        return s
    s = rng.choice(avail)
    used.add(s)
    return s


def pick_year(rng, min_year):
    r = rng.randint(0, 9)
    if r == 0:
        return min_year
    if r == 1:
        return max(1990, min_year - rng.randint(1, 4))
    if r == 2:
        return min_year + rng.randint(1, 15)
    return rng.randint(min_year, min_year + 18)


def pick_pages(rng, max_pages):
    r = rng.randint(0, 9)
    if r == 0:
        return max_pages
    if r == 1:
        return max_pages + rng.randint(1, 180)
    if r == 2:
        hi = max_pages - 1 if max_pages > 30 else 24
        return rng.randint(5, max(6, hi))
    return rng.randint(15, max_pages)


def render_lines(rng, records, style):
    out = []
    for idx, r in enumerate(records):
        sc = rng.choice(SOURCE_CUES[r["source_type"]])
        sp = TOPIC_PHRASE[r["subject"]]
        rc = f"refereed: {r['peer_reviewed']}"
        t = r["title"]
        s = r["author_surname"]
        y = r["year"]
        p = r["pages"]
        if style == "pipe":
            line = f"{t} | {s} | {y} | {p} | {sc} | {sp} | {rc}"
        elif style == "bullet":
            line = f"\u2022 {t} ({y}) \u2014 {s}, {p} pages, {sc}, subject heading {sp}, {rc}"
        elif style == "author":
            line = f"{s} {y}. {t}. {p} pp. {sc}. Subject: {sp}. {rc}"
        else:
            line = f"{t} \u2014 {s}, {y}, {p} pp, {sc}; subject heading: {sp}; {rc}"
        if style in ("dash", "author"):
            line = f"{idx + 1}. {line}"
        out.append(line)
    return "\n".join(out)


def render_input(rng, facts, instructor, dept, ref):
    topic_phrase = TOPIC_PHRASE[facts["unit_topic"]]
    min_year = facts["min_year"]
    max_pages = facts["max_pages"]
    course_code = facts["course_code"]

    yf = rng.choice([
        f"issued in {min_year} or later",
        f"published no earlier than {min_year}",
        f"with a publication year of {min_year} or newer",
        f"dated {min_year} or after",
        f"from {min_year} onward",
    ])
    pc = rng.choice([
        f"no more than {max_pages} pages",
        f"nothing longer than {max_pages} pages",
        f"capping single items at {max_pages} pages",
        f"up to {max_pages} pages each",
        f"at most {max_pages} pages per item",
    ])
    day = rng.randint(1, 28)
    month = rng.choice(MONTHS)
    yr = rng.choice([2024, 2025])
    date = f"{month} {day}, {yr}"
    place = rng.choice(PLACES)

    tmpl = rng.randint(0, 5)
    style = "pipe" if tmpl == 4 else rng.choice(["dash", "author", "bullet"])
    lines = render_lines(rng, facts["records"], style)

    if tmpl == 0:
        return (
            f"MEMORANDUM  (ref {ref})\n\n"
            f"To: Library Reserves Desk\n"
            f"From: {instructor}, {dept}\n"
            f"Date: {date}\n"
            f"Re: outside reading for {course_code}\n\n"
            f"The next unit in {course_code} is {topic_phrase}. Please build the "
            f"outside-reading reserve from the attached catalog export. Use only "
            f"items {yf}, and {pc}. Several candidates below do not meet these "
            f"limits.\n\n"
            f"Catalog export \u2014 candidates in export order:\n{lines}"
        )
    if tmpl == 1:
        return (
            f"From: {instructor} <{dept.lower()}@mail.{place}.edu>\n"
            f"To: reserves@library.{place}.edu\n"
            f"Subject: reserve request \u2014 {course_code} ({topic_phrase})\n"
            f"Ref: {ref}\n\n"
            f"Hello,\n\n"
            f"I'm assembling outside reading for the {topic_phrase} unit of "
            f"{course_code}. The rules: {yf}; {pc}. I ran a catalog search and "
            f"pasted the export below in the order it came back. Please screen "
            f"out anything that does not fit.\n\n{lines}"
        )
    if tmpl == 2:
        return (
            f"UNIVERSITY LIBRARY \u2014 READING RESERVE REQUEST\n"
            f"Request ref: {ref}\n"
            f"Course: {course_code}\n"
            f"Instructor: {instructor}, {dept}\n"
            f"Unit: {topic_phrase}\n"
            f"Selection: {yf}; {pc}.\n\n"
            f"Candidate catalog records (export order):\n{lines}"
        )
    if tmpl == 3:
        return (
            f"FACULTY RESERVE NOTICE  [{ref}]\n\n"
            f"{instructor} ({dept}) has asked the reserves desk to prepare "
            f"outside reading for {course_code}. The unit is {topic_phrase}. "
            f"Selection constraints from the instructor: {yf}, and {pc}.\n\n"
            f"Export from the shared catalog (order preserved):\n{lines}"
        )
    if tmpl == 4:
        return (
            f"CATALOG PULL \u2014 {ref}\n"
            f"Course {course_code} / unit {topic_phrase}\n"
            f"Instructor note ({date}): {yf}; {pc}.\n\n"
            f"title | author | year | pages | type | subject | refereed\n"
            f"{lines}"
        )
    return (
        f"Handoff note ({ref})\n"
        f"Course: {course_code}\n"
        f"We're on the {topic_phrase} unit now. For the outside-reading list, "
        f"{yf} and {pc} \u2014 that is what the instructor wants.\n"
        f"Catalog candidates came back like this (export order):\n{lines}"
    )


def build_row(seed, n):
    rng = Rng(seed, n)
    topic = TOPICS[n % len(TOPICS)]
    dept = rng.choice(DEPTS)
    course_code = f"{dept} {rng.randint(200, 499)}"
    min_year = rng.randint(2003, 2014)
    max_pages = rng.choice([250, 300, 350, 400, 450, 500, 600])
    instructor = f"Prof. {rng.choice(SURNAMES)}"
    ref = "R" + hashlib.sha256(f"{seed}-{n}-ref".encode()).hexdigest()[:6].upper()

    nrec = rng.randint(4, 7)
    used_titles = set()
    used_surnames = set()
    records = []
    for i in range(nrec):
        if i == 0:
            subj = topic
        elif i == 1:
            subj = TOPICS[(n + 1) % len(TOPICS)]
        else:
            subj = rng.choice(TOPICS)
        title = pick_title(rng, subj, used_titles)
        surname = pick_surname(rng, used_surnames)
        year = pick_year(rng, min_year)
        pages = pick_pages(rng, max_pages)
        stype = SOURCE_TYPES[n % len(SOURCE_TYPES)] if i == 0 else rng.choice(SOURCE_TYPES)
        peer = ("yes" if n % 2 == 0 else "no") if i == 0 else rng.choice(["yes", "no"])
        records.append({
            "title": title,
            "author_surname": surname,
            "year": year,
            "pages": pages,
            "source_type": stype,
            "subject": subj,
            "peer_reviewed": peer,
        })

    facts = {
        "course_code": course_code,
        "unit_topic": topic,
        "min_year": min_year,
        "max_pages": max_pages,
        "records": records,
    }
    input_text = render_input(rng, facts, instructor, dept, ref)
    row = {
        "id": f"v-s0648-{n:02d}",
        "sample_no": 648,
        "input": input_text,
        "facts": facts,
    }
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    n_rows = args.per_task
    seen = set()
    for n in range(n_rows):
        row = build_row(args.seed, n)
        key = " ".join(row["input"].lower().split())
        while key in seen:
            row = build_row(args.seed + "-dup", n)
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
