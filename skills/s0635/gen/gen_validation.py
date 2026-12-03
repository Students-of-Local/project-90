#!/usr/bin/env python3
"""Blind cases for compiling an outside-reading bibliography from a course packet."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 635

FOCI = ["atmospheric_science", "oceanography", "geology", "space_science"]
FOCUS_CUES = {
    "atmospheric_science": ["atmospheric science", "meteorology"],
    "oceanography": ["oceanography", "marine science"],
    "geology": ["geology", "solid earth"],
    "space_science": ["space science", "planetary science"],
}
TYPES = [
    "journal_article",
    "monograph",
    "technical_report",
    "textbook",
    "popular_article",
    "web_page",
]
TYPE_CUES = {
    "journal_article": ["journal article", "peer-reviewed"],
    "monograph": ["monograph", "scholarly book"],
    "technical_report": ["technical report", "agency report"],
    "textbook": ["textbook", "course text"],
    "popular_article": ["magazine article", "popular article"],
    "web_page": ["web page", "website"],
}
LIMITS = [24, 36, 45, 60, 75, 90, 110, 125, 150, 180]
WEEKS = [2, 4, 5, 8, 10, 12, 13, 14, 15, 16]
MINS = [1996, 1998, 2000, 2003, 2005, 2008, 2010, 2012, 2014, 2016]
MULTI = [
    "Van Der Berg",
    "De La Cruz",
    "Pacific Weather Survey",
    "North Basin Survey",
    "Gulf Current Office",
]
SINGLES = [
    "Okonkwo", "Petrov", "Ndlovu", "Sato", "Ibarra", "Kowalski", "Adeyemi",
    "Moreau", "Eriksson", "Almeida", "Novak", "Rahman", "Duarte", "Kessler",
    "Adebayo", "Lindholm", "Okeke", "Vargas", "Nielsen", "Ibrahim", "Vogel",
    "Mensah", "Horvath", "Silva", "Andersson", "Rossi", "Tanaka", "Kovacs",
    "Diallo", "Brennan", "Callahan", "Farouk", "Holst", "Iversen", "Jurado",
    "Kapoor", "Moretti", "Nygaard", "Pacheco", "Quintero", "Radek", "Solberg",
    "Ueda", "Yamamoto", "Zeller",
]
TW1 = [
    "Coastal", "Abyssal", "Basalt", "Fault", "Storm", "Tidal", "Shelf",
    "Mantle", "Mesoscale", "Craton", "Ionospheric", "Stratospheric",
    "Estuarine", "Glacial", "Seismic", "Aerosol", "Eddy", "Benthic",
    "Aeolian", "Lacustrine",
]
TW2 = [
    "Upwelling", "Mixing", "Scarp", "Track", "Front", "Break", "Xenolith",
    "Margin", "Drift", "Plume", "Layer", "Core", "Dust", "Bloom", "Pulse",
    "Band", "Crest", "Trough", "Vein", "Lobe",
]
TW3 = [
    "Dynamics", "Notes", "Trends", "Maps", "Rates", "Chronology", "Structure",
    "Patterns", "Records", "Profiles", "Signals", "Budgets", "Sections",
    "Sketches", "Outlines", "Indices", "Diagrams", "Summaries", "Traces",
    "Contours",
]
COLLEGES = [
    "Harbor State College",
    "Red Cedar College",
    "Northline College",
    "Gray Harbor College",
    "Inland Bluff College",
    "Cape Meridian College",
    "Westfield College",
    "High Plains College",
    "Lakeward College",
    "Mesa College",
]
PACKETS = [
    "Cedar", "Larch", "Maple", "Aspen", "Birch", "Alder", "Spruce", "Hemlock",
    "Willow", "Poplar", "Rowan", "Hazel",
]
EXTRAS = ["Upper", "Lower", "Inner", "Outer"]
MESS = [
    "A handwritten arrow points at the pile and the liaison did not interpret it.",
    "One photocopy is faded along the left edge and the text that remains is still complete.",
    "A sticky note says see the syllabus and adds no other instruction.",
    "The staples were removed so the sheets could be scanned, and the order below is the scan order.",
    "A second copy of the routing slip was blank and was not transcribed here.",
    "The cart tag was smudged and the desk rewrote the packet name above.",
    "An earlier draft list was crossed out in pencil and is not transcribed.",
    "The liaison numbered nothing, so the order below is simply the order of the printout.",
    "A torn corner removed no words from the candidate text.",
    "The department assistant initialed the margin and did not mark any candidate in or out.",
]
SNAKE = (
    "atmospheric_science",
    "space_science",
    "journal_article",
    "popular_article",
    "technical_report",
    "web_page",
    "course_focus",
    "min_year",
    "weekly_page_limit",
    "semester_weeks",
    "material_type",
)


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        n = self.n
        self.n += 1
        seed = self.seed
        return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")

    def randint(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def pick(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.randint(0, len(pool) - 1)))
        return out


def shuffle(bag, rows):
    for i in range(len(rows) - 1, 0, -1):
        j = bag.randint(0, i)
        rows[i], rows[j] = rows[j], rows[i]


def make_title(bag, used, index):
    for _ in range(40):
        raw = bag.choice(TW1) + " " + bag.choice(TW2) + " " + bag.choice(TW3)
        if index % 5 == 1:
            title = raw.lower()
        elif index % 5 == 2:
            title = raw.upper()
        else:
            title = raw
        if title not in used:
            used.add(title)
            return title
    sys.exit(1)


def packet_name(row):
    base = PACKETS[row % len(PACKETS)]
    if row < len(PACKETS):
        return base
    return base + " " + EXTRAS[(row // len(PACKETS)) % len(EXTRAS)]


def policy(variant, focus, ymin, weekly, weeks):
    focus_s = [
        "The course header names " + focus + " as the subject the outside reading list must stay on.",
        "Outside reading for the seminar is restricted to " + focus + ", as written across the top of the course header.",
        "Header line on the syllabus: subject " + focus + " for the outside reading list.",
        "Keep the compiled bibliography inside " + focus + " because that is the subject printed on the course header.",
    ][variant]
    year_s = [
        "The earliest publication year accepted is " + str(ymin) + " for every item sent to that list.",
        "Accepted imprints begin with publication year " + str(ymin) + " and later ones remain eligible for the list.",
        "Cut off for age is publication year " + str(ymin) + ", and older imprints stay off the compiled list entirely.",
        "Earliest imprint the committee will accept on the list: " + str(ymin) + ", with older cards pulled before compilation.",
    ][variant]
    cap_s = [
        "Students are assigned at most " + str(weekly) + " pages in any single week.",
        "The reading load for one week tops out at " + str(weekly) + " pages on the syllabus margin beside the assignment.",
        "Syllabus margin permits " + str(weekly) + " pages as the most a student reads in one week for this assignment.",
        "One week of outside reading may include " + str(weekly) + " pages and then the student stops.",
    ][variant]
    span_s = [
        "The outside reading assignment runs for " + str(weeks) + " weeks in the posted term grid.",
        "Faculty reserved " + str(weeks) + " weeks on the term grid for the outside reading assignment and no other project.",
        "Grid for the outside reading assignment shows " + str(weeks) + " weeks of class meetings and seminar dates.",
        "Compilation covers " + str(weeks) + " weeks, matching the outside reading assignment window on the registrar sheet.",
    ][variant]
    orders = [
        (focus_s, year_s, cap_s, span_s),
        (cap_s, span_s, focus_s, year_s),
        (year_s, focus_s, span_s, cap_s),
        (span_s, focus_s, cap_s, year_s),
    ]
    return " ".join(orders[variant])


def item_sentence(it, style):
    a, t, y, p = it["author"], it["title"], it["year"], it["pages"]
    k, s = it["type_cue"], it["subject_cue"]
    y, p = str(y), str(p)
    if style == 0:
        return (
            a + " is the first author on " + t + ", the imprint is " + y + ", the record is classed as " + k
            + ", the shelf heading is " + s + ", and the excerpt students would read runs " + p
            + " pages in the pulled copy."
        )
    if style == 1:
        return (
            "The card opens with " + t + ", credits " + a + " as first author, shows imprint " + y
            + ", marks the record classed as " + k + ", gives the shelf heading as " + s
            + ", and sets the assigned excerpt at " + p + " pages for the seminar copy."
        )
    if style == 2:
        return (
            "Printed " + y + ", the piece " + t + " by " + a + " is classed as " + k + " under " + s
            + ", and the passage clipped for the outside reading file runs " + p + " pages in the library copy."
        )
    if style == 3:
        return (
            "Shelf heading " + s + " holds a record classed as " + k + " titled " + t + " by " + a
            + ", printed " + y + ", with the assigned passage covering " + p + " pages of the physical copy on the cart."
        )
    if style == 4:
        return (
            "The clipped passage runs " + p + " pages in " + t + ", authored by " + a + ", printed " + y
            + ", classed as " + k + " under the heading " + s + " on the unsorted printout for compilation."
        )
    if style == 5:
        return (
            "Register row for compilation lists author " + a + ", title " + t + ", imprint " + y
            + ", form classed as " + k + ", shelf heading " + s + ", and excerpt length " + p
            + " pages, still unchecked against the course rules."
        )
    if style == 6:
        return (
            "From the unsorted pile, " + t + " by " + a + " carries imprint " + y + ", is classed as " + k
            + ", carries shelf heading " + s + ", and the student excerpt from that copy is " + p + " pages long."
        )
    return (
        "Bibliographic slip for the compilation lists author " + a + ", title " + t + ", imprint " + y
        + " recorded by the desk, form classed as " + k + ", shelf heading " + s + ", and excerpt " + p
        + " pages retained for the outside reading review."
    )


def document(kind, college, packet, mess, rules, body):
    if kind == 0:
        parts = [
            "MEMORANDUM",
            "From the library liaison at " + college + " to the instructor of record.",
            "Re: packet " + packet + ". Compile the bibliography of specialized materials for the outside reading assignment.",
            rules,
            "Candidate records follow in the order the search was printed. They are not yet a bibliography.",
            body,
            mess,
            "End of packet " + packet + ".",
        ]
    elif kind == 1:
        parts = [
            "Hello,",
            "I left packet " + packet + " unsorted at " + college + " so you can compile the bibliography of specialized materials.",
            body,
            "The syllabus rules clipped to the pile are these.",
            rules,
            mess,
            "Send the finished outside reading list back when it is compiled.",
        ]
    elif kind == 2:
        parts = [
            "Faculty meeting notes, " + college + ", packet " + packet + ".",
            "The chair asked the instructor to compile a bibliography of specialized materials for the outside reading assignment, working from the liaison printout rather than from memory.",
            rules,
            "Unsorted candidates read into the notes in print order.",
            body,
            mess,
            "The committee adjourned without editing the slips.",
        ]
    elif kind == 3:
        parts = [
            "Database export cover, " + college + " library, batch " + packet + ".",
            "Use this export to compile the outside reading bibliography. Records are in retrieval order and still include material the course may set aside.",
            rules,
            body,
            mess,
        ]
    elif kind == 4:
        parts = [
            "Reading-list worksheet " + packet + " for " + college + ".",
            "The slips below were gathered before the rules were applied. Compile the bibliography of specialized materials only after you read the rules at the foot of this sheet.",
            body,
            mess,
            "Rules copied from the course header and the registrar grid for the outside reading assignment:",
            rules,
        ]
    elif kind == 5:
        parts = [
            "Liaison desk log, " + college + ", bundle " + packet + ".",
            "Morning search left these candidates on the cart for the instructor who will compile the outside reading bibliography of specialized materials.",
            body,
            "Afternoon note, rules confirmed with the department assistant:",
            rules,
            mess,
            "Cart returned to the workroom with the printout still unsorted.",
        ]
    elif kind == 6:
        parts = [
            "Note from the department chair, " + college + ".",
            "Packet " + packet + " is the raw material for the outside reading assignment. Please compile the bibliography of specialized materials and set aside anything that falls outside the header rules.",
            rules,
            "The attached search printout was not screened.",
            body,
            mess,
        ]
    elif kind == 7:
        parts = [
            "Transmittal for packet " + packet + ", " + college + " circulation desk.",
            "A coffee stain covers the corner and the barcode sheet was recopied, but the candidate text below is complete. Compile the outside reading bibliography of specialized materials from it.",
            body,
            mess,
            "Rules for that compilation, taken from the syllabus stapled behind the stain:",
            rules,
        ]
    elif kind == 8:
        parts = [
            "Shared drive folder " + packet + " at " + college + ", opened for the outside reading assignment.",
            "File A is the course rules. File B is the unsorted library export. Compile the bibliography of specialized materials from both together.",
            "File A.",
            rules,
            "File B.",
            body,
            mess,
        ]
    else:
        parts = [
            "Reserve request " + packet + " filed by the instructor at " + college + ".",
            "The request asks the library to hold sources while the instructor compiles a bibliography of specialized materials for the outside reading assignment.",
            "Sources named on the request, in the order written on the form:",
            body,
            mess,
            "Constraints written in the request box:",
            rules,
            "The desk has not checked the slips against those constraints.",
        ]
    return "\n".join(parts)


def boundary_has(text, phrase):
    if not phrase.strip():
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = text[i - 1] if i else ""
        after = text[end] if end < len(text) else ""
        if (i == 0 or not before.isalnum()) and (end == len(text) or not after.isalnum()):
            return True
        start = i + 1


def has_int(text, number):
    token = str(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        end = i + len(token)
        before = text[i - 1] if i else ""
        after = text[end] if end < len(text) else ""
        if before.isdigit() or after.isdigit() or before == "." or after == ".":
            start = i + 1
            continue
        if before == "-" and (i < 2 or not text[i - 2].isalnum()):
            start = i + 1
            continue
        if after == "," and end + 3 <= len(text) and text[end + 1:end + 4].isdigit():
            start = i + 1
            continue
        return True


def stated_ok(text, items, focus_cue, ymin, weekly, weeks):
    if not boundary_has(text.lower(), focus_cue.lower()):
        return False
    if not (has_int(text, ymin) and has_int(text, weekly) and has_int(text, weeks)):
        return False
    for it in items:
        if not boundary_has(text, it["author"]):
            return False
        if not boundary_has(text, it["title"]):
            return False
        if not boundary_has(text.lower(), it["type_cue"].lower()):
            return False
        if not boundary_has(text.lower(), it["subject_cue"].lower()):
            return False
        if not (has_int(text, it["year"]) and has_int(text, it["pages"])):
            return False
    return True


def build_items(bag, row, focus, weekly, min_year):
    n_items = 5 + bag.randint(0, 2)
    flip = row % 2
    types = [TYPES[(row + i) % 6] for i in range(n_items)]
    off = FOCI[(row + 1) % 4]
    if off == focus:
        off = FOCI[(row + 2) % 4]
    subjects = []
    for i in range(n_items):
        subjects.append(off if i % 3 == 2 else focus)
    subjects[0] = focus
    subjects[1] = off
    years = []
    pages = []
    for i in range(n_items):
        if i == 0:
            years.append(min_year + bag.randint(1, 6))
            pages.append(bag.randint(8, weekly))
        elif i == 1:
            years.append(min_year - 1)
            pages.append(bag.randint(8, 40))
        elif i == 2:
            years.append(min_year)
            pages.append(weekly)
        elif i == 3:
            years.append(min_year + bag.randint(0, 5))
            pages.append(weekly + 1)
        elif i == 4:
            years.append(min_year - bag.randint(8, 18))
            pages.append(weekly + bag.randint(40, 110))
        else:
            years.append(min_year + bag.randint(0, 7))
            pages.append(bag.randint(6, 30))
    authors = bag.pick(SINGLES, n_items)
    authors[0] = MULTI[row % len(MULTI)]
    if n_items >= 4 and row % 2 == 0:
        authors[3] = authors[0]
    used = set()
    titles = [make_title(bag, used, i) for i in range(n_items)]
    twin = titles[0].lower()
    if twin not in used and twin != titles[0]:
        titles[4] = twin
        authors[4] = authors[0]
    items = []
    for i in range(n_items):
        items.append({
            "author": authors[i],
            "title": titles[i],
            "year": years[i],
            "pages": pages[i],
            "material_type": types[i],
            "subject": subjects[i],
            "type_cue": TYPE_CUES[types[i]][flip],
            "subject_cue": FOCUS_CUES[subjects[i]][flip],
        })
    shuffle(bag, items)
    return items


def render_row(row, focus_cue, min_year, weekly, weeks, items):
    kind = row % 10
    rules = policy(kind % 4, focus_cue, min_year, weekly, weeks)
    body = "\n".join(item_sentence(it, (row * 5 + 3) % 8) for it in items)
    return document(kind, COLLEGES[row % len(COLLEGES)], packet_name(row), MESS[row % len(MESS)], rules, body)


def facts_of(focus, min_year, weekly, weeks, items):
    return {
        "course_focus": focus,
        "min_year": min_year,
        "weekly_page_limit": weekly,
        "semester_weeks": weeks,
        "items": [
            {
                "author": it["author"],
                "title": it["title"],
                "year": it["year"],
                "pages": it["pages"],
                "material_type": it["material_type"],
                "subject": it["subject"],
            }
            for it in items
        ],
    }


def folded(text):
    return " ".join(text.lower().split())


def generate(seed, per_task):
    bag = Bag(seed)
    focus_offset = bag.randint(0, 3)
    limit_offset = bag.randint(0, 9)
    week_offset = bag.randint(0, 9)
    year_offset = bag.randint(0, 9)
    rows = []
    seen_ids = set()
    seen_inputs = set()
    for row in range(per_task):
        focus = FOCI[(row + focus_offset) % 4]
        weekly = LIMITS[(row + limit_offset) % 10]
        weeks = WEEKS[(row + week_offset) % 10]
        min_year = MINS[(row + year_offset) % 10]
        focus_cue = FOCUS_CUES[focus][row % 2]
        items = build_items(bag, row, focus, weekly, min_year)
        text = render_row(row, focus_cue, min_year, weekly, weeks, items)
        if any(bad in text for bad in SNAKE) or not stated_ok(text, items, focus_cue, min_year, weekly, weeks):
            sys.exit(1)
        ident = "v-t635-" + f"{row:02d}"
        if len(ident) > 42 or not ident.startswith("v-"):
            sys.exit(1)
        norm = folded(text)
        if ident in seen_ids or norm in seen_inputs:
            sys.exit(1)
        seen_ids.add(ident)
        seen_inputs.add(norm)
        rows.append({
            "id": ident,
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts_of(focus, min_year, weekly, weeks, items),
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    for obj in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
