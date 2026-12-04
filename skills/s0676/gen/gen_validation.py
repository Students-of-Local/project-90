import argparse
import hashlib
import json
import sys

SAMPLE_NO = 676

TOPICS = [
    "ethics",
    "metaphysics",
    "epistemology",
    "philosophy_of_religion",
    "comparative_religion",
]

TOPIC_CUES = {
    "ethics": ["ethics", "moral philosophy"],
    "metaphysics": ["metaphysics"],
    "epistemology": ["epistemology", "theory of knowledge"],
    "philosophy_of_religion": ["philosophy of religion"],
    "comparative_religion": ["comparative religion"],
}

KIND_CUES = {
    "primary_text": ["primary source", "original text"],
    "scholarly_study": ["secondary study", "scholarly study"],
}

MEDIUM_CUES = {
    "book": ["monograph", "bound book"],
    "journal_article": ["journal article"],
    "web_page": ["web page", "website"],
}

ACCESS_CUES = {
    "in_library": ["held by the library", "on the shelf"],
    "open_access": ["open access"],
    "unavailable": ["not available", "out of print, no copy"],
}

SURNAMES = [
    "Aldren", "Bristow", "Calloway", "Elbridge", "Farrow", "Gresham",
    "Holcomb", "Jessup", "Keene", "Moreau", "Nilsen", "Oakley",
    "Pellham", "Redmond", "Trelawny", "Underhill", "Vickers", "Wainwright",
    "Harrow", "Solano", "Okonkwo", "Novak", "Elbaz", "Ferris", "Godwin",
    "Hale", "Idris", "Junot", "Phelan", "Rusk", "Sato", "Bergstrom",
    "Cho", "Ibarra", "Navarro", "Adelman", "Crowe", "Dimitrov", "Engel",
    "Faustin",
]

COLLEGES = [
    "Hollins", "Westmere", "Calder", "Bexley", "Dunwich", "Langford",
    "Pembroke", "Sutter", "Yarrow", "Quinton",
]

PACKETS = [
    "Aster", "Bramble", "Cinder", "Dorset", "Finch", "Gable", "Ivy",
    "Jasper", "Kelp", "Linden",
]

PLACES = [
    "North Hall", "Cedar Annex", "West Stacks", "Lampier Room", "Quarry Wing",
    "Birch Seminar Room", "South Carrel", "Old Quad Office", "River Stacks",
    "Glass Reading Room",
]

TERMS = ["Fall term", "Spring term", "Winter term", "Summer term"]

W1 = [
    "Silent", "Distant", "Hidden", "Measured", "Wandering", "Broken", "Civil",
    "Inner", "Public", "Ancient", "Living", "Quiet", "Severe", "Gentle",
    "Copper", "Silver", "Narrow", "Broad", "Late", "Early", "Common", "Rare",
    "Final", "First",
]
W2 = [
    "Measure", "Witness", "Threshold", "Canon", "Archive", "Garden", "Statute",
    "Lantern", "Harbor", "Council", "Margin", "Pilgrim", "Dialogue", "Inquiry",
    "Treatise", "Commentary", "Lectures", "Foundations", "Shadows", "Ritual",
    "Column", "Pathway", "Ledger", "Signal",
]
W3 = [
    "Duty", "Being", "Doubt", "Grace", "Cause", "Form", "Mind", "Law", "Faith",
    "Will", "Nature", "Order", "Truth", "Hope", "Justice", "Mercy", "Reason",
    "Wonder", "Memory", "Labor",
]

FRAMES = [
    "{college} College\n{place}\nPacket {packet}\nThe philosophy faculty asked the instructor to compile a bibliography for an outside reading assignment.",
    "Minutes from the bibliography workshop\n{college} College, {place}, packet {packet}\nThe workshop gathered candidate materials so a bibliography can be compiled for outside reading.",
    "Reserve desk worksheet\n{college} College\nLocation: {place}. File name: {packet}.\nPurpose: compile the bibliography that will support the outside reading assignment.",
    "Interlibrary batch cover\nPrepared at {college} College for the instructor who will compile the outside reading bibliography.\nPickup point: {place}. Batch name: {packet}.",
    "To the instructor of record at {college} College\nFrom the department secretary\nPlace: {place}\nDossier: {packet}\nPlease compile the bibliography for the outside reading assignment described here.",
    "Acquisitions docket, {college} College\nMeeting place: {place}\nDocket: {packet}\nThe docket is for the instructor who must compile a bibliography for outside reading.",
    "Undergraduate studies charge\n{college} College, {place}\nCharge token: {packet}\nCompile a bibliography of specialized materials for the outside reading assignment.",
    "Catalog export pasted into the seminar file\nCampus: {college} College. Room notes: {place}. Export label: {packet}.\nThe seminar file is the working packet the instructor will use to compile an outside reading bibliography.",
    "Bookstore adoption packet with library notes\n{college} College\nCounter: {place}. Adoption file: {packet}.\nThe bookstore sent these candidate materials so the instructor can compile an outside reading bibliography.",
    "Faculty dossier for outside reading\n{college} College, {place}, marked {packet}\nThe dossier gathers specialized materials the instructor will compile into a bibliography.",
]

TERM_LINES = [
    "The charge applies to the {term}.",
    "This packet was opened for the {term}.",
    "The worksheet covers the {term}.",
    "The batch serves the {term}.",
    "The dossier is for the {term}.",
    "The docket is for the {term}.",
    "The charge covers the {term}.",
    "The export was pulled for the {term}.",
    "The adoption file is for the {term}.",
    "The list is being built for the {term}.",
]

SPECS = [
    "The specialty of this outside reading assignment is {cue}.",
    "The minutes record the assignment specialty as {cue}.",
    "The course charge names the specialty {cue}.",
    "The assignment names {cue} as its specialty.",
    "The specialty written on the charge is {cue}.",
    "Selectors were told the specialty is {cue}.",
    "The outside reading assignment is limited to {cue}.",
    "The seminar file requests the heading {cue}.",
    "The adoption note names the specialty {cue}.",
    "This outside reading assignment is in {cue}.",
]

RULES = [
    "The earliest publication year allowed for a scholarly study is {year}. A primary source is exempt.",
    "A secondary study must be dated {year} or later, while an original text is exempt.",
    "Use {year} as the earliest publication year allowed for a scholarly study. An original text is exempt.",
    "A secondary study published before {year} is too early. A primary source is exempt.",
    "The earliest publication year allowed for a secondary study is {year}. An original text may be older.",
    "Keep a scholarly study only when its imprint is {year} or later. A primary source is exempt.",
    "Any scholarly study earlier than {year} falls outside this assignment. An original text is exempt.",
    "A secondary study must reach the imprint {year}. A primary source is exempt from that imprint rule.",
    "Set the earliest publication year allowed for a scholarly study at {year}. An original text is exempt.",
    "A secondary study is in range only from {year} onward. A primary source is exempt.",
]

RULE_CUES = [
    ("scholarly study", "primary source"),
    ("secondary study", "original text"),
    ("scholarly study", "original text"),
    ("secondary study", "primary source"),
    ("secondary study", "original text"),
    ("scholarly study", "primary source"),
    ("scholarly study", "original text"),
    ("secondary study", "primary source"),
    ("scholarly study", "original text"),
    ("secondary study", "primary source"),
]

ORDERS = [
    "The slips below are the candidate materials, kept in packet order.",
    "Entries stay in the order the packet presents them.",
    "Register rows follow the packet and were not re-sorted.",
    "Cards appear in packet order.",
    "The attached records stay in the order received.",
    "Vendor lines are copied in packet order.",
    "Source lines follow in packet order.",
    "Export order matches the packet.",
    "Lines remain in the order the packet arrived.",
    "Each entry below is one candidate, in packet order.",
]

FOOTERS = [
    "End of liaison packet. No further slips were attached.",
    "The workshop stopped after the last entry above.",
    "The worksheet stops here.",
    "End of the batch. Later requests were filed under a different cover.",
    "The secretary attached nothing after the last record.",
    "End of the docket.",
    "End of the charge. No further source lines were sent.",
    "The export stops here.",
    "The adoption packet stops here.",
    "The dossier stops with the entry above.",
]

LABELS = [
    "Slip", "Note", "Row", "Card", "Entry", "Line", "Item", "Extract",
    "Annotation", "Leaf",
]

MIXES = [
    [
        ("on", "cutoff", "scholarly_study", "book", "in_library"),
        ("on", "oldstudy", "scholarly_study", "journal_article", "in_library"),
        ("on", "ancient", "primary_text", "book", "open_access"),
        ("off1", "after", "scholarly_study", "book", "open_access"),
        ("on", "after2", "scholarly_study", "web_page", "unavailable"),
        ("off2", "oldprim", "primary_text", "journal_article", "in_library"),
    ],
    [
        ("on", "after", "scholarly_study", "journal_article", "open_access"),
        ("on", "before1", "scholarly_study", "book", "in_library"),
        ("on", "ancient", "primary_text", "web_page", "open_access"),
        ("off1", "after2", "scholarly_study", "book", "in_library"),
        ("on", "oldprim", "primary_text", "book", "unavailable"),
        ("on", "after3", "scholarly_study", "journal_article", "unavailable"),
    ],
    [
        ("on", "ancient", "primary_text", "book", "in_library"),
        ("on", "oldprim", "primary_text", "journal_article", "open_access"),
        ("on", "oldstudy", "scholarly_study", "book", "in_library"),
        ("off1", "ancientb", "primary_text", "book", "open_access"),
        ("on", "after", "scholarly_study", "web_page", "open_access"),
        ("off2", "after2", "scholarly_study", "journal_article", "unavailable"),
        ("on", "cutoff", "scholarly_study", "book", "in_library"),
    ],
    [
        ("on", "after", "scholarly_study", "book", "in_library"),
        ("on", "before1", "scholarly_study", "book", "open_access"),
        ("on", "oldprim", "primary_text", "journal_article", "unavailable"),
        ("off1", "after2", "scholarly_study", "web_page", "open_access"),
        ("off2", "after3", "scholarly_study", "journal_article", "in_library"),
        ("on", "after4", "primary_text", "book", "open_access"),
    ],
]


def has_phrase(text, phrase):
    if not phrase:
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not text[i - 1].isalnum()
        end = i + len(phrase)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def has_number(text, number):
    token = str(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before_digit = i > 0 and text[i - 1].isdigit()
        after_digit = i + len(token) < len(text) and text[i + len(token)].isdigit()
        before_minus = i > 0 and text[i - 1] == "-"
        if not before_digit and not after_digit and not before_minus:
            return True
        start = i + 1


def digit_runs(text):
    runs = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i + 1
            while j < n and text[j].isdigit():
                j += 1
            runs.append(text[i:j])
            i = j
        else:
            i += 1
    return runs


def fold_ws_lower(text):
    return " ".join(text.lower().split())


def norm_wording(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif ch.isspace():
            if not out or out[-1] != " ":
                out.append(" ")
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out).strip()


def article(phrase):
    art = "an" if phrase[:1] in "aeiou" else "a"
    return art + " " + phrase


def cue_for(table, value, index, slot):
    options = table[value]
    return options[(index + slot) % len(options)]


def hashed_int(seed, n, counter):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    block = hashlib.sha256(base + counter.to_bytes(4, "big")).digest()
    return int.from_bytes(block[:8], "big")


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.counter = 0

    def randint(self, lo, hi):
        if lo > hi:
            raise ValueError("bad range")
        span = hi - lo + 1
        value = hashed_int(self.seed, self.n, self.counter)
        self.counter += 1
        return lo + (value % span)


def shuffled(rng, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = rng.randint(0, i)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def pick_year(rng, lo, hi, used):
    if lo > hi:
        raise RuntimeError("year range")
    span = hi - lo + 1
    start = rng.randint(0, span - 1)
    k = 0
    while k < span:
        y = lo + ((start + k) % span)
        if y not in used:
            used.add(y)
            return y
        k += 1
    raise RuntimeError("no free year")


def year_for(code, rng, earliest, used):
    if code == "cutoff":
        if earliest in used:
            raise RuntimeError("cutoff collision")
        used.add(earliest)
        return earliest
    if code == "before1":
        y = earliest - 1
        if y in used:
            raise RuntimeError("before collision")
        used.add(y)
        return y
    ranges = {
        "ancient": (1200, 1500),
        "ancientb": (1501, 1690),
        "oldprim": (1701, 1890),
        "oldstudy": (earliest - 25, earliest - 2),
        "after": (earliest + 1, earliest + 3),
        "after2": (earliest + 4, earliest + 6),
        "after3": (earliest + 7, earliest + 9),
        "after4": (earliest + 10, earliest + 12),
    }
    lo, hi = ranges[code]
    return pick_year(rng, lo, hi, used)


def compose_title(rng):
    a = W1[rng.randint(0, len(W1) - 1)]
    b = W2[rng.randint(0, len(W2) - 1)]
    c = W3[rng.randint(0, len(W3) - 1)]
    pattern = rng.randint(0, 5)
    if pattern == 0:
        return a + " " + b
    if pattern == 1:
        return "The " + b + " of " + c
    if pattern == 2:
        return a + " " + c
    if pattern == 3:
        return b + " and " + c
    if pattern == 4:
        return "Readings on " + c
    return a + " " + b + " of " + c


def title_conflict(title, used):
    for other in used:
        if title == other or has_phrase(title, other) or has_phrase(other, title):
            return True
    return False


def pick_title(rng, used):
    attempt = 0
    while attempt < 100:
        title = compose_title(rng)
        attempt += 1
        if title[:1] == " " or title[-1:] == " " or "  " in title:
            continue
        if title_conflict(title, used):
            continue
        bad = False
        for surname in SURNAMES:
            if has_phrase(title, surname):
                bad = True
                break
        if bad:
            continue
        used.add(title)
        return title
    n = 0
    while n < 26:
        title = "Supplement " + chr(ord("A") + n)
        n += 1
        if title_conflict(title, used):
            continue
        used.add(title)
        return title
    raise RuntimeError("title space")


def pick_name(rng, used):
    choices = []
    for surname in SURNAMES:
        if surname not in used:
            choices.append(surname)
    name = choices[rng.randint(0, len(choices) - 1)]
    used.add(name)
    return name


def b0(it):
    return (
        f"This slip lists {it['surname']} as the lead author surname on {it['title']}, "
        f"with the imprint {it['year']}. "
        f"The catalogue heading is {it['topic']}. "
        f"Staff classed it as {article(it['kind'])} and as {article(it['medium'])}. "
        f"Student access: {it['access']}."
    )


def b1(it):
    return (
        f"Student access for this note is {it['access']}. "
        f"It was received as {article(it['medium'])}, classed as {article(it['kind'])}, "
        f"and stamped with the imprint {it['year']}. "
        f"The catalogue heading reads {it['topic']}. "
        f"Lead author surname {it['surname']}; title {it['title']}."
    )


def b2(it):
    return (
        f"{it['year']} | {it['access']} | {it['medium']} | {it['kind']} | "
        f"{it['topic']} | {it['title']} | {it['surname']}"
    )


def b3(it):
    return (
        f"The lending card shows student access as {it['access']}. "
        f"The carrier is {article(it['medium'])} and the record type is {article(it['kind'])}. "
        f"The title on the card is {it['title']}. "
        f"The lead author surname on the card is {it['surname']}. "
        f"The imprint is {it['year']} and the catalogue heading is {it['topic']}."
    )


def b4(it):
    return (
        f"The attached record gives the title {it['title']} and the lead author surname {it['surname']}. "
        f"It carries the imprint {it['year']} under the catalogue heading {it['topic']}. "
        f"The office called it {article(it['kind'])} in the form of {article(it['medium'])}. "
        f"The access line reads {it['access']}."
    )


def b5(it):
    return (
        f"The vendor line puts the carrier {it['medium']} and student access {it['access']} "
        f"ahead of the other details. "
        f"The record type is {it['kind']} and the catalogue heading is {it['topic']}. "
        f"The imprint is {it['year']}. The title is {it['title']}. "
        f"The lead author surname is {it['surname']}."
    )


def b6(it):
    return (
        f"The source line starts from the imprint {it['year']} and the catalogue heading {it['topic']}. "
        f"The record type is {it['kind']}, the carrier is {it['medium']}, "
        f"and student access is {it['access']}. "
        f"The title is given as {it['title']}. "
        f"The lead author surname is given as {it['surname']}."
    )


def b7(it):
    return (
        f"This extract applies the catalogue heading {it['topic']} to the title {it['title']}. "
        f"The lead author surname on the extract is {it['surname']}. "
        f"The imprint {it['year']} was taken from the title page. "
        f"The record type is {it['kind']}, the carrier is {it['medium']}, "
        f"and student access is {it['access']}."
    )


def b8(it):
    return (
        f"The margin note says student access is {it['access']} and the record type is {it['kind']}. "
        f"The carrier is {it['medium']}. The catalogue heading is {it['topic']}. "
        f"The imprint is {it['year']}. "
        f"The title is {it['title']} and the lead author surname is {it['surname']}."
    )


def b9(it):
    return (
        f"On this leaf, student access comes first: {it['access']}. "
        f"Then the carrier {it['medium']} and the record type {it['kind']}. "
        f"The catalogue heading is {it['topic']}. "
        f"The imprint {it['year']} sits above the title {it['title']} "
        f"and the lead author surname {it['surname']}."
    )


BLOCKERS = [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9]


def all_cues():
    found = []
    for table in (TOPIC_CUES, KIND_CUES, MEDIUM_CUES, ACCESS_CUES):
        for options in table.values():
            for phrase in options:
                found.append(phrase)
    return found


def static_ok():
    cues = all_cues()
    index = 0
    while index < len(FRAMES):
        text = FRAMES[index].format(college="Hollins", place="North Hall", packet="Aster")
        text += "\n" + TERM_LINES[index].format(term="Fall term")
        text += "\n" + SPECS[index].format(cue="QQQ")
        text += "\n" + ORDERS[index]
        text += "\n" + FOOTERS[index]
        for phrase in cues:
            if has_phrase(text, phrase):
                raise RuntimeError("static cue")
        if digit_runs(text):
            raise RuntimeError("static digit")
        index += 1
    index = 0
    while index < len(RULES):
        text = RULES[index].format(year=1111)
        study, primary = RULE_CUES[index]
        if not has_phrase(text, study) or not has_phrase(text, primary):
            raise RuntimeError("rule cue")
        if not has_number(text, 1111):
            raise RuntimeError("rule year")
        index += 1
    sentinel = {
        "surname": "SURN",
        "title": "TITL",
        "year": 2222,
        "topic": "TOPC",
        "kind": "KIND",
        "medium": "MEDM",
        "access": "ACCS",
    }
    for blocker in BLOCKERS:
        text = blocker(sentinel)
        for phrase in cues:
            if has_phrase(text, phrase):
                raise RuntimeError("block cue")


def make_header(layout, college, place, packet, term, topic_phrase, year):
    frame = FRAMES[layout].format(college=college, place=place, packet=packet)
    term_line = TERM_LINES[layout].format(term=term)
    spec = SPECS[layout].format(cue=topic_phrase)
    rule = RULES[layout].format(year=year)
    return frame + "\n" + term_line + "\n" + spec + " " + rule + "\n" + ORDERS[layout]


def join_blocks(layout, blocks):
    if layout == 2:
        header = (
            "Imprint | Student access | Carrier | Record type | Catalogue heading | "
            "Title | Lead author surname"
        )
        return header + "\n" + "\n".join(blocks)
    parts = []
    letters = "ABCDEFGH"
    i = 0
    while i < len(blocks):
        parts.append(LABELS[layout] + " " + letters[i] + "\n" + blocks[i])
        i += 1
    return "\n\n".join(parts)


def render(layout, college, place, packet, term, topic_phrase, year, views):
    blocks = []
    for view in views:
        blocks.append(BLOCKERS[layout](view))
    body = join_blocks(layout, blocks)
    head = make_header(layout, college, place, packet, term, topic_phrase, year)
    return head + "\n\n" + body + "\n\n" + FOOTERS[layout]


def build_items(rng, index, topic, earliest):
    mix = MIXES[index % len(MIXES)]
    base = TOPICS.index(topic)
    topic_map = {
        "on": topic,
        "off1": TOPICS[(base + 1) % len(TOPICS)],
        "off2": TOPICS[(base + 2) % len(TOPICS)],
    }
    used_years = set()
    used_names = set()
    used_titles = set()
    facts = []
    views = []
    slot = 0
    for spec in mix:
        topic_key, year_code, kind, medium, availability = spec
        item_topic = topic_map[topic_key]
        year = year_for(year_code, rng, earliest, used_years)
        surname = pick_name(rng, used_names)
        title = pick_title(rng, used_titles)
        facts.append({
            "author_surname": surname,
            "title": title,
            "year": year,
            "topic": item_topic,
            "work_kind": kind,
            "medium": medium,
            "availability": availability,
        })
        views.append({
            "surname": surname,
            "title": title,
            "year": year,
            "topic": cue_for(TOPIC_CUES, item_topic, index, slot),
            "kind": cue_for(KIND_CUES, kind, index, slot),
            "medium": cue_for(MEDIUM_CUES, medium, index, slot),
            "access": cue_for(ACCESS_CUES, availability, index, slot),
        })
        slot += 1
    paired = shuffled(rng, list(zip(facts, views)))
    facts = []
    views = []
    for fact, view in paired:
        facts.append(fact)
        views.append(view)
    return facts, views


def allowed_phrases(topic_phrase, layout, views):
    allowed = set()
    allowed.add(topic_phrase)
    study, primary = RULE_CUES[layout]
    allowed.add(study)
    allowed.add(primary)
    for view in views:
        allowed.add(view["topic"])
        allowed.add(view["kind"])
        allowed.add(view["medium"])
        allowed.add(view["access"])
    return allowed


def id_ok(value):
    if not value.startswith("v-"):
        return False
    body = value[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def fail(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)


def check_row(row, topic_phrase, layout, views):
    facts = row["facts"]
    text = row["input"]
    if set(row) != {"id", "sample_no", "input", "facts"}:
        fail("row keys")
    if not id_ok(row["id"]):
        fail("bad id")
    if row["sample_no"] != SAMPLE_NO or type(row["sample_no"]) is not int:
        fail("sample")
    if type(text) is not str or text.strip() == "":
        fail("input")
    if set(facts) != {"assignment_topic", "earliest_year", "items"}:
        fail("fact keys")
    if facts["assignment_topic"] not in TOPICS:
        fail("assignment")
    if type(facts["earliest_year"]) is not int:
        fail("earliest type")
    if not has_phrase(text, topic_phrase):
        fail("missing assignment cue")
    if not has_number(text, facts["earliest_year"]):
        fail("missing earliest")
    study, primary = RULE_CUES[layout]
    if not has_phrase(text, study) or not has_phrase(text, primary):
        fail("missing rule cue")
    if type(facts["items"]) is not list or len(facts["items"]) != len(views):
        fail("items")
    item_keys = {
        "author_surname", "title", "year", "topic", "work_kind", "medium", "availability",
    }
    years = {facts["earliest_year"]}
    i = 0
    while i < len(facts["items"]):
        item = facts["items"][i]
        view = views[i]
        if set(item) != item_keys:
            fail("item keys")
        if type(item["year"]) is not int:
            fail("item year")
        for key in ("author_surname", "title", "topic", "work_kind", "medium", "availability"):
            if type(item[key]) is not str or item[key].strip() == "" or item[key] != item[key].strip():
                fail("bad string")
        if item["topic"] not in TOPICS:
            fail("item topic")
        if item["work_kind"] not in KIND_CUES or item["medium"] not in MEDIUM_CUES:
            fail("item enum")
        if item["availability"] not in ACCESS_CUES:
            fail("item access")
        if item["author_surname"] != view["surname"] or item["title"] != view["title"]:
            fail("view mismatch")
        if item["year"] != view["year"]:
            fail("year mismatch")
        if not has_phrase(text, view["surname"]) or not has_phrase(text, view["title"]):
            fail("missing name or title")
        if not has_phrase(text, view["topic"]) or not has_phrase(text, view["kind"]):
            fail("missing topic or kind")
        if not has_phrase(text, view["medium"]) or not has_phrase(text, view["access"]):
            fail("missing medium or access")
        if not has_number(text, item["year"]):
            fail("missing item year")
        years.add(item["year"])
        i += 1
    allowed_years = set()
    for year in years:
        allowed_years.add(str(year))
    for run in digit_runs(text):
        if run not in allowed_years:
            fail("stray digits")
    allowed = allowed_phrases(topic_phrase, layout, views)
    for phrase in all_cues():
        if has_phrase(text, phrase) and phrase not in allowed:
            fail("extra cue")
    lowered = text.lower()
    if "bibliography" not in lowered or "outside reading" not in lowered:
        fail("task frame")


def coverage_ok(rows):
    n = len(rows)
    if n < 2:
        return
    assignment = set()
    topic = set()
    kind = set()
    medium = set()
    access = set()
    for row in rows:
        facts = row["facts"]
        assignment.add(facts["assignment_topic"])
        for item in facts["items"]:
            topic.add(item["topic"])
            kind.add(item["work_kind"])
            medium.add(item["medium"])
            access.add(item["availability"])
    if len(assignment) < 2 or len(topic) < 2 or len(kind) < 2 or len(medium) < 2 or len(access) < 2:
        fail("enum coverage")
    if n >= 10:
        if assignment != set(TOPICS) or topic != set(TOPICS):
            fail("topic coverage")
        if kind != set(KIND_CUES) or medium != set(MEDIUM_CUES) or access != set(ACCESS_CUES):
            fail("full enum coverage")
    seen_ids = set()
    seen_inputs = set()
    wordings = {}
    for row in rows:
        if row["id"] in seen_ids:
            fail("dup id")
        seen_ids.add(row["id"])
        folded = fold_ws_lower(row["input"])
        if folded in seen_inputs:
            fail("dup input")
        seen_inputs.add(folded)
        wording = norm_wording(row["input"])
        wordings[wording] = wordings.get(wording, 0) + 1
    most = 0
    for count in wordings.values():
        if count > most:
            most = count
    if most > n / 2:
        fail("wording variety")


def make_id(index):
    body = "t676-" + format(index, "02d")
    if len(body) > 40:
        body = "t" + str(index)
    return "v-" + body


def build_row(seed, index):
    rng = Rng(seed, index)
    topic = TOPICS[index % len(TOPICS)]
    topic_phrase = cue_for(TOPIC_CUES, topic, index, 0)
    earliest = 1992 + rng.randint(0, 16)
    facts_items, views = build_items(rng, index, topic, earliest)
    layout = index % 10
    college = COLLEGES[index % len(COLLEGES)]
    place = PLACES[index % len(PLACES)]
    packet = PACKETS[index % len(PACKETS)]
    term = TERMS[index % len(TERMS)]
    text = render(layout, college, place, packet, term, topic_phrase, earliest, views)
    row = {
        "id": make_id(index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "assignment_topic": topic,
            "earliest_year": earliest,
            "items": facts_items,
        },
    }
    check_row(row, topic_phrase, layout, views)
    return row


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        fail("negative count")
    static_ok()
    rows = []
    i = 0
    while i < args.per_task:
        rows.append(build_row(args.seed, i))
        i += 1
    coverage_ok(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
