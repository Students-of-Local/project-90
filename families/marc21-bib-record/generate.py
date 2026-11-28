"""Synthetic generator for marc21-bib-record (MARC 21 Format for Bibliographic Data, LoC).

RDA content choices requiring cataloguer judgment (subject headings, authority disambiguation)
are intentionally excluded; grading covers deterministic MARC 21 tags 020, 100, 245, 250, 264, 300
and indicator rules (100 ind1=1, 245 ind1=1 & ind2=nonfiling chars by language, 264 ind2=1).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import pymarc

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "marc21-bib-record"
STANDARD_REF = "MARC 21 Format for Bibliographic Data (LoC: 020, 100, 245, 250, 264, 300; Appendix E)"
SOURCE_URL = "https://www.loc.gov/marc/bibliographic/"
SOURCE_VERSION = "MARC 21 Format for Bibliographic Data (LoC Update, verified 2026-11-28)"
LICENSE_STR = "Public Domain (Library of Congress MARC 21 specification; synthetic catalog entries)"

NONFILING: dict[str, list[str]] = {
    "eng": ["The ", "An ", "A "],
    "fre": ["Les ", "Une ", "Le ", "La ", "Un ", "L'"],
    "ger": ["Eine ", "Der ", "Die ", "Das ", "Ein "],
    "spa": ["Las ", "Los ", "Una ", "El ", "La ", "Un "],
}

PUB_TITLES = {
    "eng": ["The Salt Marsh Atlas", "A Primer of Bridge Timber", "An Introduction to Coastal Tides", "Die Casting in Foundry Practice", "Northern Rail Signals", "The Ledger of Harbor Pilots"],
    "fre": ["Les Ponts de Loire", "Le Cahier Maritime", "La Carte des Vents", "L'Atelier de Verre", "Une Histoire du Sel", "Chroniques du Nord"],
    "ger": ["Die Brücke im Nebel", "Der Alte Kompass", "Das Buch der Mühlen", "Ein Leitfaden der Optik", "Eine Reise nach Süden", "Werkzeuge der Bergleute"],
    "spa": ["El Mapa de Madera", "La Ruta del Norte", "Los Faros de Piedra", "Las Velas del Sur", "Una Guía de Relojes", "Estudios de Cerámica"],
}
SEAL_TITLES = {
    "eng": ["The Copper Foundry Manual", "A History of Canal Locks", "An Atlas of Alpine Passes", "Die Making for Precision Tools", "Winter Signal Charts", "The Watchmaker's Almanac"],
    "fre": ["Les Jardins de Pierre", "Le Traité des Horloges", "La Mesure du Temps", "L'Arbre de Fer", "Un Carnet d'Hiver", "Notes de Géodésie"],
    "ger": ["Die Kunst des Druckens", "Der Grüne Atlas", "Das Handbuch der Seile", "Ein Weg durch Täler", "Eine Studie der Klänge", "Karten des Meeres"],
    "spa": ["El Taller de Papel", "La Crónica del Puerto", "Los Caminos de Sal", "Las Torres de Agua", "Un Manual de Puentes", "Tratado de Navegación"],
}

PUB_AUTHORS = [("Elena", "Vance"), ("Marcus", "Hale"), ("Nadia", "Sato"), ("Owen", "Bauer"), ("Clara", "Delgado"), ("Tariq", "Nasser")]
SEAL_AUTHORS = [("Beatrix", "Alder"), ("Cedric", "Carver"), ("Daphne", "Dumont"), ("Felix", "Holm"), ("Ingrid", "Keller"), ("Oscar", "Mercer")]

PUB_PLACES = [("Boston", "Harbor Press"), ("Chicago", "Lakefront Books"), ("Lyon", "Éditions Claire"), ("Munich", "Berg Verlag"), ("Madrid", "Editorial Brújula")]
SEAL_PLACES = [("Seattle", "Cascade Press"), ("Denver", "Summit House"), ("Bordeaux", "Presses du Fleuve"), ("Hamburg", "Elbe Verlag"), ("Valencia", "Prensa del Mar")]


def _make_isbn13(rng: random.Random, is_sealed: bool) -> str:
    prefix = "979" if is_sealed else "978"
    body = prefix + "".join(str(rng.randint(0, 9)) for _ in range(9))
    tot = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(body))
    cd = str((10 - (tot % 10)) % 10)
    return body + cd


def _nonfiling(title: str, lang: str) -> str:
    for art in NONFILING[lang]:
        if title.lower().startswith(art.lower()):
            return str(len(art))
    return "0"


def build_marcxml(
    isbn13: str,
    first: str,
    last: str,
    title: str,
    lang: str,
    edition: str | None,
    place: str,
    publisher: str,
    year: int,
    pages: int,
    height_cm: int,
) -> str:
    rec = pymarc.Record()
    rec.add_field(pymarc.Field(tag="020", indicators=[" ", " "], subfields=[pymarc.Subfield("a", isbn13)]))
    rec.add_field(pymarc.Field(tag="100", indicators=["1", " "], subfields=[pymarc.Subfield("a", f"{last}, {first}.")]))
    rec.add_field(
        pymarc.Field(
            tag="245",
            indicators=["1", _nonfiling(title, lang)],
            subfields=[
                pymarc.Subfield("a", f"{title} /"),
                pymarc.Subfield("c", f"{first} {last}."),
            ],
        )
    )
    if edition:
        rec.add_field(pymarc.Field(tag="250", indicators=[" ", " "], subfields=[pymarc.Subfield("a", edition)]))
    rec.add_field(
        pymarc.Field(
            tag="264",
            indicators=[" ", "1"],
            subfields=[
                pymarc.Subfield("a", f"{place} :"),
                pymarc.Subfield("b", f"{publisher},"),
                pymarc.Subfield("c", f"{year}."),
            ],
        )
    )
    rec.add_field(
        pymarc.Field(
            tag="300",
            indicators=[" ", " "],
            subfields=[
                pymarc.Subfield("a", f"{pages} pages ;"),
                pymarc.Subfield("c", f"{height_cm} cm"),
            ],
        )
    )
    return pymarc.record_to_xml(rec, namespace=True).decode("utf-8")


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    titles_by_lang = SEAL_TITLES if is_sealed else PUB_TITLES
    authors = SEAL_AUTHORS if is_sealed else PUB_AUTHORS
    places = SEAL_PLACES if is_sealed else PUB_PLACES

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        lang = rng.choice(["eng", "fre", "ger", "spa"])
        title = rng.choice(titles_by_lang[lang])
        first, last = rng.choice(authors)
        place, pub = rng.choice(places)
        year = rng.randint(2016, 2025) if is_sealed else rng.randint(1998, 2015)
        pages = rng.randint(112, 540)
        cm = rng.choice([20, 21, 22, 23, 24, 25, 26])
        edition = rng.choice([None, None, "2nd ed.", "3rd ed.", "Rev. ed."])
        isbn13 = _make_isbn13(rng, is_sealed)
        isbn_disp = f"{isbn13[:3]}-{isbn13[3]}-{isbn13[4:7]}-{isbn13[7:12]}-{isbn13[12]}"

        style = rng.choices(["structured", "prose"], weights=[45, 55])[0]
        ed_line = f"\nEdition: {edition}" if edition else ""
        if style == "structured":
            tp = (
                f"Title: {title}\nAuthor: {first} {last}{ed_line}\n"
                f"Imprint: {place} : {pub}, {year}\nExtent: {pages} pages, {cm} cm\nISBN: {isbn_disp}"
            )
            diff = "easy" if lang == "eng" else "medium"
        else:
            ed_phrase = f" ({edition})" if edition else ""
            if not is_sealed:
                tp = (
                    f"Title page transcription — {title}{ed_phrase}, by {first} {last}. "
                    f"Published in {place} by {pub} in {year}. Physical volume has {pages} pages and measures {cm} cm. ISBN {isbn_disp}."
                )
            else:
                tp = (
                    f"Colophon record: {first} {last} authored {title}{ed_phrase}; "
                    f"imprint reads {pub}, {place} ({year}). Collated at {pages} pages, height {cm} cm; ISBN-13 {isbn_disp}."
                )
            diff = "hard"

        if is_inc:
            miss = rng.choice([["language_code"], ["title_page_text"]])
            inp: dict[str, Any] = {
                "title_page_text": None if "title_page_text" in miss else tp,
                "language_code": None if "language_code" in miss else lang,
            }
            expected: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"title_page_text": tp, "language_code": lang}
            expected = build_marcxml(isbn13, first, last, title, lang, edition, place, pub, year, pages, cm)

        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=idx,
                inp=inp,
                expected=expected,
                incomplete=is_inc,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=Path(__file__),
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )
    return rows
