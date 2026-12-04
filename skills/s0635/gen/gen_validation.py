import argparse
import hashlib
import json
import string
import sys

NL = chr(10)
SAMPLE_NO = 635

TOPICS = [
    "seismology",
    "oceanography",
    "meteorology",
    "glaciology",
    "planetary_science",
]

TOPIC_CUES = {
    "seismology": ["seismology", "earthquake"],
    "oceanography": ["oceanography", "ocean circulation"],
    "meteorology": ["meteorology", "weather forecasting"],
    "glaciology": ["glaciology", "ice sheets"],
    "planetary_science": ["planetary science", "planetary geology"],
}

FORMATS = [
    "journal_article",
    "book_chapter",
    "textbook",
    "agency_report",
    "website",
    "conference_abstract",
]

FORMAT_CUES = {
    "journal_article": ["journal article", "peer-reviewed paper"],
    "book_chapter": ["book chapter", "chapter in edited volume"],
    "textbook": ["textbook", "course text"],
    "agency_report": ["agency report", "technical report"],
    "website": ["website", "web page"],
    "conference_abstract": ["conference abstract", "meeting abstract"],
}

ALL_CUES = [phrase for group in list(TOPIC_CUES.values()) + list(FORMAT_CUES.values()) for phrase in group]

WIRE_ONLY = [
    "journal_article",
    "book_chapter",
    "agency_report",
    "conference_abstract",
    "planetary_science",
    "assignment_topic",
    "earliest_year",
    "max_pages",
]

SEMINARS = {
    "seismology": "Tremor Seminar",
    "oceanography": "Basin Seminar",
    "meteorology": "Squall Seminar",
    "glaciology": "Firn Seminar",
    "planetary_science": "Crater Seminar",
}

COUNTS = [4, 5, 6, 7, 8, 9, 10, 7, 5, 8]

BASE_ROLES = ["year_edge", "page_edge", "just_old", "off_topic"]
EXTRA_ROLES = ["mid", "just_long", "site", "abstract", "short_text", "huge_text"]

LASTS = [
    "Adeyemi", "Novak", "Okonkwo", "Petrov", "Duarte", "Singh", "Moreau",
    "Lindstrom", "Vargas", "Holm", "Ibarra", "Kruger", "Abbas", "Pell",
    "Brennan", "Nwosu", "Halberg", "Quint", "Faber", "Elwood", "Marchetti",
    "Sorensen", "Dalca", "Paredes", "Ueda", "Brooks", "Keller", "Nash",
    "Rahman", "Vogel", "Estes", "Cho", "Lund", "Meyer", "Horvat", "Paquet",
    "Yilmaz", "Ramos", "Kowalski", "Bennett", "Drummond", "Ferris", "Okada",
    "Silva", "Nguyen", "Ito", "Santos", "Bergstrom", "Nwankwo", "Qureshi",
]

PLACES = [
    "Northvale", "Redcedar", "Millhaven", "Hightower", "Eastmarsh", "Grayhaven",
    "Lowater", "Bellwether", "Ashford", "Dunwick", "Kelso", "Marlow", "Penfield",
    "Quarry", "Ridgeway", "Tavish", "Umber", "Solano", "Hartwick", "Bramley",
]

UNITS = [
    "Survey Office", "Field Desk", "Records Unit", "Observatory", "Study Group",
    "Mapping Bench", "Archive Desk", "Seminar Office", "Reading Desk", "Collections Unit",
]

ADJECTIVES = [
    "Basal", "Rapid", "Quiet", "Deep", "Late", "Inland", "Coastal", "Polar",
    "Arid", "Crustal", "Thermal", "Annual", "Global", "Local", "Hidden", "Active",
    "Stable", "Remote", "Shallow", "Broad", "Narrow", "Upper", "Lower", "Northern",
    "Southern", "Eastern", "Western", "Central", "Outer", "Inner",
]

NOUNS = [
    "Tremor", "Fault", "Rift", "Mantle", "Tide", "Current", "Squall", "Front",
    "Glacier", "Firn", "Crater", "Regolith", "Basin", "Ridge", "Vent", "Plume",
    "Eddy", "Shelf", "Orbit", "Magma", "Sediment", "Delta", "Dune", "Fog",
    "Hail", "Drift", "Moraine", "Caldera", "Aurora", "Comet",
]

OBJECTS = [
    "Records", "Models", "Notes", "Survey", "Atlas", "Primer", "Methods", "Signals",
    "Profiles", "Patterns", "History", "Outline", "Sketches", "Measures", "Traces",
    "Cycles", "Maps", "Fieldwork", "Diagrams", "Samples", "Ledger", "Index",
    "Summary", "Appendix", "Memo", "Bulletin", "Handbook", "Overview", "Account", "Log",
]


def mix(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def u64(seed, n):
    return int.from_bytes(mix(seed, n)[:8], "big")


def has_number(text, number):
    token = str(number)
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        before = text[found - 1] if found > 0 else " "
        after_at = found + len(token)
        after = text[after_at] if after_at < len(text) else " "
        if (not before.isdigit()) and (not after.isdigit()):
            return True
        start = found + 1


def has_phrase(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found > 0 else " "
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else " "
        if (not before.isalnum()) and (not after.isalnum()):
            return True
        start = found + 1


def contains_cue(text):
    folded = text.lower()
    for phrase in ALL_CUES:
        if has_phrase(folded, phrase):
            return True
    return False


def permute(seed, token, items):
    out = list(items)
    k = len(out) - 1
    while k > 0:
        j = u64(seed, token + "-" + str(k)) % (k + 1)
        out[k], out[j] = out[j], out[k]
        k -= 1
    return out


def clashes(candidate, other):
    return has_phrase(candidate, other) or has_phrase(other, candidate)


def person_at(seed, tag, k):
    last = LASTS[u64(seed, "last-" + tag + "-" + str(k)) % len(LASTS)]
    initial = string.ascii_uppercase[u64(seed, "ini-" + tag + "-" + str(k)) % 26]
    return last + ", " + initial + "."


def org_at(seed, tag, k):
    place = PLACES[u64(seed, "place-" + tag + "-" + str(k)) % len(PLACES)]
    unit = UNITS[u64(seed, "unit-" + tag + "-" + str(k)) % len(UNITS)]
    return place + " " + unit


def title_at(seed, tag, k):
    adjective = ADJECTIVES[u64(seed, "adj-" + tag + "-" + str(k)) % len(ADJECTIVES)]
    noun = NOUNS[u64(seed, "noun-" + tag + "-" + str(k)) % len(NOUNS)]
    obj = OBJECTS[u64(seed, "obj-" + tag + "-" + str(k)) % len(OBJECTS)]
    return adjective + " " + noun + " " + obj


def assign_names(seed, index, sources, used_titles):
    used = set()
    j = 0
    while j < len(sources):
        source = sources[j]
        tag = str(index) + "-" + str(j)
        k = 0
        chosen = False
        while k < 400:
            if source["format"] in ("agency_report", "website"):
                author = org_at(seed, tag, k)
            else:
                author = person_at(seed, tag, k)
            title = title_at(seed, tag, k)
            blocked = title in used_titles or author in used or title in used
            blocked = blocked or contains_cue(title) or contains_cue(author)
            blocked = blocked or clashes(title, author)
            if not blocked:
                for other in used:
                    if clashes(title, other) or clashes(author, other):
                        blocked = True
                        break
            if not blocked:
                source["author"] = author
                source["title"] = title
                used.add(author)
                used.add(title)
                used_titles.add(title)
                chosen = True
                break
            k += 1
        if not chosen:
            raise RuntimeError("name selection failed")
        j += 1


def spec_for(role, seed, index, topic, earliest, cap):
    others = [item for item in TOPICS if item != topic]
    other = others[u64(seed, "other-" + str(index)) % len(others)]
    if role == "year_edge":
        pages = cap if (u64(seed, "both-" + str(index)) % 2 == 1) else cap - 10
        return {"year": earliest, "pages": pages, "topic": topic, "format": "journal_article"}
    if role == "page_edge":
        return {"year": earliest + 3, "pages": cap, "topic": topic, "format": "book_chapter"}
    if role == "mid":
        return {"year": earliest + 6, "pages": cap - 4, "topic": topic, "format": "agency_report"}
    if role == "just_old":
        return {"year": earliest - 1, "pages": cap - 7, "topic": topic, "format": "journal_article"}
    if role == "just_long":
        return {"year": earliest + 2, "pages": cap + 1, "topic": topic, "format": "agency_report"}
    if role == "off_topic":
        return {"year": earliest + 4, "pages": cap - 3, "topic": other, "format": "book_chapter"}
    if role == "site":
        return {"year": earliest + 1, "pages": 6, "topic": topic, "format": "website"}
    if role == "abstract":
        return {"year": earliest + 7, "pages": 4, "topic": topic, "format": "conference_abstract"}
    if role == "short_text":
        return {"year": earliest + 5, "pages": 22, "topic": topic, "format": "textbook"}
    if role == "huge_text":
        pages = 410 + (u64(seed, "huge-" + str(index)) % 40)
        return {"year": earliest + 8, "pages": pages, "topic": topic, "format": "textbook"}
    raise RuntimeError("unknown role")


def opening(layout, seminar, cue, earliest, cap):
    if layout == 0:
        return NL.join([
            "Northvale Library, reserve desk",
            "Outside reading packet for the " + seminar + ".",
            "Compile a bibliography of specialized materials from the catalog slips below.",
            "The assignment is on " + cue + ".",
            "Accept " + str(earliest) + " and every later imprint. Accept a length of " + str(cap) + " and every shorter reading.",
            "Leave unused slips clipped behind the finished list.",
        ])
    if layout == 1:
        return NL.join([
            "From the desk of Redcedar Library collections",
            "Message to the " + seminar + " faculty lead",
            "Subject line: outside reading bibliography of specialized materials",
            "The seminar assignment covers " + cue + ".",
            "The earliest acceptable imprint is " + str(earliest) + ". The largest acceptable length is " + str(cap) + ".",
            "Columns run heading, writer, carrier, subject, length, imprint.",
            "Candidates are listed in the order the shelves were walked.",
        ])
    if layout == 2:
        return NL.join([
            "Millhaven reading committee, informal minutes",
            "The committee is gathering specialized materials for outside reading in the " + seminar + ".",
            "Discussion stayed on " + cue + ".",
            "Works from the year " + str(earliest) + " qualify, and so do newer ones. Readings that run " + str(cap) + " qualify, and so do shorter ones.",
            "The clerk recorded each candidate as it was passed across the table.",
        ])
    if layout == 3:
        return NL.join([
            "Hightower College",
            "Worksheet for an outside reading bibliography of specialized materials",
            "Seminar: " + seminar,
            "Assignment subject: " + cue,
            "Floor imprint " + str(earliest) + " (that imprint counts). Ceiling length " + str(cap) + " (that length counts).",
            "Row order is carrier, then subject, then writer, then imprint, then heading, then length.",
        ])
    if layout == 4:
        return NL.join([
            "Eastmarsh catalog window",
            "Extract pulled for the " + seminar + " outside reading bibliography of specialized materials.",
            "Heading on the request: " + cue + ".",
            "Eligible imprint begins at " + str(earliest) + ". Eligible length ends at " + str(cap) + ".",
            "Field tags below are AA writer, BB heading, CC imprint, DD length, EE subject, FF carrier.",
        ])
    if layout == 5:
        return NL.join([
            "Grayhaven subject search, narrative log",
            "The search supports a bibliography of specialized materials for outside reading.",
            "Seminar name: " + seminar + ". Topic wording on the request: " + cue + ".",
            "Keep the year " + str(earliest) + " and years after it. Keep the length " + str(cap) + " and lengths under it.",
            "Each candidate below was copied from the catalog screen in shelf order.",
        ])
    if layout == 6:
        return NL.join([
            "Lowater approval-plan shipment note",
            "These items were boxed for the " + seminar + " as possible specialized materials for outside reading.",
            "The faculty marked the subject " + cue + ".",
            "An imprint of " + str(earliest) + " is still eligible, and later imprints are eligible. A length of " + str(cap) + " is still eligible, and shorter lengths are eligible.",
            "Return slips are stacked in the order the box was opened.",
        ])
    if layout == 7:
        return NL.join([
            "Bellwether reading room, call-slip bundle",
            "Bundle for compiling specialized materials into an outside reading bibliography.",
            "Requested by the " + seminar + ".",
            "The bundle subject is " + cue + ".",
            "Inclusion starts at " + str(earliest) + " and includes that year. Inclusion stops at " + str(cap) + " and includes that length.",
            "Slips sit in walk order.",
        ])
    if layout == 8:
        return NL.join([
            "Cinder Ridge archive list",
            "Outside reading, specialized materials, " + seminar + ".",
            "The archivist tagged the request with " + cue + ".",
            str(earliest) + " counts, and later imprints count. " + str(cap) + " counts, and shorter lengths count.",
            "Each entry is two lines. First line is imprint, carrier, subject. Second line is writer, heading, length.",
            "Entries were copied from the finding aid in the order found.",
        ])
    if layout == 9:
        return NL.join([
            "Portsolent acquisitions register",
            "Register excerpt for an outside reading bibliography of specialized materials.",
            "Seminar noted in the margin: " + seminar + ".",
            "The subject noted beside it: " + cue + ".",
            "An imprint of " + str(earliest) + " stays eligible, as does any newer imprint. A length of " + str(cap) + " stays eligible, as does any shorter length.",
            "Columns run writer, heading, imprint, length, subject, carrier.",
        ])
    raise RuntimeError("layout")


def closing(layout):
    closings = [
        "End of Northvale packet.",
        "End of Redcedar message.",
        "End of Millhaven minutes.",
        "End of Hightower worksheet.",
        "End of Eastmarsh extract.",
        "End of Grayhaven log.",
        "End of Lowater shipment note.",
        "End of Bellwether bundle.",
        "End of Cinder Ridge list.",
        "End of Portsolent register.",
    ]
    return closings[layout]


def source_block(layout, source):
    author = source["author"]
    title = source["title"]
    year = str(source["year"])
    pages = str(source["pages"])
    topic = source["topic_cue"]
    kind = source["format_cue"]
    if layout == 0:
        return NL.join([
            "Catalog slip",
            "Writer: " + author,
            "Heading: " + title,
            "Imprint: " + year,
            "Length: " + pages,
            "Subject: " + topic,
            "Carrier: " + kind,
        ])
    if layout == 1:
        return title + " | " + author + " | " + kind + " | " + topic + " | " + pages + " | " + year
    if layout == 2:
        return "Passed across the table: imprint " + year + ", length " + pages + ", carrier " + kind + ", subject " + topic + ", heading " + title + ", writer " + author + "."
    if layout == 3:
        return kind + " / " + topic + " / " + author + " / " + year + " / " + title + " / " + pages
    if layout == 4:
        return NL.join([
            "AA " + author,
            "BB " + title,
            "CC " + year,
            "DD " + pages,
            "EE " + topic,
            "FF " + kind,
        ])
    if layout == 5:
        return NL.join([
            "Screen capture.",
            "Heading " + title + ".",
            "Writer " + author,
            "Imprint " + year + ".",
            "Length " + pages + ".",
            "Subject " + topic + ".",
            "Carrier " + kind + ".",
        ])
    if layout == 6:
        return NL.join([
            "Return slip",
            "Carrier: " + kind,
            "Subject: " + topic,
            "Length: " + pages,
            "Imprint: " + year,
            "Writer: " + author,
            "Heading: " + title,
        ])
    if layout == 7:
        return NL.join([
            "Call slip",
            "Name: " + author,
            "Work: " + title,
            "Class: " + topic,
            "Medium: " + kind,
            "Issued: " + year,
            "Run: " + pages,
        ])
    if layout == 8:
        return NL.join([
            year + " -- " + kind + " -- " + topic,
            author + " -- " + title + " -- " + pages,
        ])
    if layout == 9:
        quote = '"'
        return quote + author + quote + "," + quote + title + quote + "," + year + "," + pages + "," + quote + topic + quote + "," + quote + kind + quote
    raise RuntimeError("layout")


def render(layout, seminar, cue, earliest, cap, sources):
    blocks = [source_block(layout, source) for source in sources]
    separator = NL if layout == 9 else NL + NL
    body = separator.join(blocks)
    return opening(layout, seminar, cue, earliest, cap) + NL + NL + body + NL + NL + closing(layout) + NL


def fold_space(text):
    return " ".join(text.lower().split())


def wording_key(text):
    pieces = []
    digits = []
    for char in text:
        if char.isdigit():
            digits.append(char)
        else:
            if digits:
                pieces.append("0")
                digits = []
            pieces.append(char)
    if digits:
        pieces.append("0")
    return " ".join("".join(pieces).split())


def verify(text, facts, assign_cue):
    if "pages" in text.lower() or "pp." in text.lower():
        raise RuntimeError("page wording")
    for wire in WIRE_ONLY:
        if wire in text:
            raise RuntimeError("wire value in input")
    if set(facts.keys()) != {"assignment_topic", "earliest_year", "max_pages", "sources"}:
        raise RuntimeError("fact keys")
    if type(facts["earliest_year"]) is not int or type(facts["max_pages"]) is not int:
        raise RuntimeError("int type")
    if facts["assignment_topic"] not in TOPICS:
        raise RuntimeError("topic")
    if not has_phrase(text, assign_cue):
        raise RuntimeError("assignment cue")
    if not has_number(text, facts["earliest_year"]) or not has_number(text, facts["max_pages"]):
        raise RuntimeError("bounds")
    sources = facts["sources"]
    if type(sources) is not list or not (4 <= len(sources) <= 10):
        raise RuntimeError("source count")
    cursor = -1
    title_at_pos = -1
    for source in sources:
        if set(source.keys()) != {"author", "title", "year", "pages", "topic", "format"}:
            raise RuntimeError("source keys")
        if type(source["year"]) is not int or type(source["pages"]) is not int:
            raise RuntimeError("source int")
        if type(source["author"]) is not str or type(source["title"]) is not str:
            raise RuntimeError("source str")
        if source["author"].strip() == "" or source["title"].strip() == "":
            raise RuntimeError("blank string")
        if source["topic"] not in TOPICS or source["format"] not in FORMATS:
            raise RuntimeError("enum")
        if not has_phrase(text, source["author"]) or not has_phrase(text, source["title"]):
            raise RuntimeError("string missing")
        if not has_number(text, source["year"]) or not has_number(text, source["pages"]):
            raise RuntimeError("number missing")
        topic_hit = False
        for phrase in TOPIC_CUES[source["topic"]]:
            if has_phrase(text, phrase):
                topic_hit = True
        if not topic_hit:
            raise RuntimeError("topic cue")
        format_hit = False
        for phrase in FORMAT_CUES[source["format"]]:
            if has_phrase(text, phrase):
                format_hit = True
        if not format_hit:
            raise RuntimeError("format cue")
        found_author = text.find(source["author"], cursor + 1)
        found_title = text.find(source["title"], title_at_pos + 1)
        if found_author < 0 or found_title < 0:
            raise RuntimeError("order")
        cursor = found_author
        title_at_pos = found_title


def build_one(seed, sample_no, index, used_titles):
    shift = u64(seed, "topic-shift") % len(TOPICS)
    topic = TOPICS[(shift + index) % len(TOPICS)]
    assign_cue = TOPIC_CUES[topic][(index // len(TOPICS)) % 2]
    earliest = 2001 + (u64(seed, "year-" + str(index)) % 12)
    cap = 30 + (u64(seed, "cap-" + str(index)) % 31)
    count_shift = u64(seed, "counts") % len(COUNTS)
    n_src = COUNTS[(count_shift + index) % len(COUNTS)]
    roles = permute(seed, "roles-" + str(index), BASE_ROLES + EXTRA_ROLES[: n_src - 4])
    sources = []
    for role in roles:
        spec = spec_for(role, seed, index, topic, earliest, cap)
        spec["role"] = role
        sources.append(spec)
    need = FORMATS[index % len(FORMATS)]
    present = [item["format"] for item in sources]
    if need not in present:
        for item in sources:
            if item["role"] == "off_topic":
                item["format"] = need
                break
    bit = u64(seed, "cuebit") % 2
    j = 0
    while j < len(sources):
        item = sources[j]
        item["topic_cue"] = TOPIC_CUES[item["topic"]][(index + j + bit) % 2]
        item["format_cue"] = FORMAT_CUES[item["format"]][(index + j + bit) % 2]
        j += 1
    assign_names(seed, index, sources, used_titles)
    layout = (u64(seed, "layouts") + index) % 10
    text = render(layout, SEMINARS[topic], assign_cue, earliest, cap, sources)
    fact_sources = []
    for item in sources:
        fact_sources.append({
            "author": item["author"],
            "title": item["title"],
            "year": item["year"],
            "pages": item["pages"],
            "topic": item["topic"],
            "format": item["format"],
        })
    facts = {
        "assignment_topic": topic,
        "earliest_year": earliest,
        "max_pages": cap,
        "sources": fact_sources,
    }
    verify(text, facts, assign_cue)
    tag = mix(seed, "id-" + str(sample_no) + "-" + str(index)).hex()[:6]
    ident = "v-" + str(sample_no) + "-" + str(index).zfill(2) + "-" + tag
    return {"id": ident, "sample_no": sample_no, "input": text, "facts": facts}


def build_rows(seed, per_task):
    rows = []
    used_titles = set()
    seen_ids = set()
    seen_inputs = set()
    wording_counts = {}
    index = 0
    while index < per_task:
        row = build_one(seed, SAMPLE_NO, index, used_titles)
        ident = row["id"]
        if not ident.startswith("v-"):
            raise RuntimeError("id prefix")
        body = ident[2:]
        if not (1 <= len(body) <= 40):
            raise RuntimeError("id length")
        for char in body:
            if char not in string.ascii_letters and char not in string.digits and char != "-":
                raise RuntimeError("id char")
        folded = fold_space(row["input"])
        if ident in seen_ids or folded in seen_inputs:
            raise RuntimeError("duplicate")
        seen_ids.add(ident)
        seen_inputs.add(folded)
        key = wording_key(row["input"])
        wording_counts[key] = wording_counts.get(key, 0) + 1
        if "expected" in row:
            raise RuntimeError("expected")
        rows.append(row)
        index += 1
    for count in wording_counts.values():
        if count * 2 > per_task:
            raise RuntimeError("wording")
    topics = {row["facts"]["assignment_topic"] for row in rows}
    if per_task >= 2 and len(topics) < 2:
        raise RuntimeError("topic variety")
    formats = set()
    for row in rows:
        for source in row["facts"]["sources"]:
            formats.add(source["format"])
    if per_task >= 1 and len(formats) < 2:
        raise RuntimeError("format variety")
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    rows = build_rows(args.seed, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + NL)


if __name__ == "__main__":
    main(sys.argv[1:])
