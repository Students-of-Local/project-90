#!/usr/bin/env python3
"""Deterministic eval generator for html-head-audit.

Each case is a record (title, description, canonical, og:title, viewport, headings,
images). The renderer turns that record into a raw HTML document, and the expected
answer is computed by parsing the rendered HTML with html.parser. The skill is never
invoked here.

Usage:
    python3 scripts/eval_generators/html-head-audit.py --split dev
    python3 scripts/eval_generators/html-head-audit.py --split heldout
"""

from __future__ import annotations

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "html-head-audit" / "evals"


# ---------------------------------------------------------------------------
# Reference parser: the single independent source of ground truth.
# ---------------------------------------------------------------------------
def collapse(text: str) -> str:
    return " ".join(text.split())


def norm_value(value: str | None) -> str | None:
    if value is None:
        return None
    collapsed = collapse(value)
    return collapsed if collapsed else None


class HeadAuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self._title_seen = False
        self._title_open = False
        self._title_buf: list[str] = []
        self.description: str | None = None
        self.canonical: str | None = None
        self.og_title: str | None = None
        self.has_viewport = False
        self.h1_count = 0
        self.images_missing_alt = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "title":
            if not self._title_seen and not self._title_open:
                self._title_seen = True
                self._title_open = True
                self._title_buf = []
        elif tag == "meta":
            name = a.get("name", "").strip().lower()
            prop = a.get("property", "").strip().lower()
            if name == "description" and self.description is None:
                self.description = a.get("content")
            if name == "viewport":
                self.has_viewport = True
            if prop == "og:title" and self.og_title is None:
                self.og_title = a.get("content")
        elif tag == "link":
            rel = a.get("rel", "").strip().lower()
            if "canonical" in rel.split() and self.canonical is None:
                self.canonical = a.get("href")
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img":
            alt = a.get("alt")
            if alt is None or collapse(alt) == "":
                self.images_missing_alt += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title" and self._title_open:
            self._title_open = False
            self.title = "".join(self._title_buf)

    def handle_data(self, data: str) -> None:
        if self._title_open:
            self._title_buf.append(data)


def expected_from_html(html: str) -> dict[str, Any]:
    parser = HeadAuditParser()
    parser.feed(html)
    parser.close()
    if parser._title_open and not parser.title:
        parser.title = "".join(parser._title_buf)
    return {
        "title": norm_value(parser.title),
        "description": norm_value(parser.description),
        "canonical": norm_value(parser.canonical),
        "h1_count": parser.h1_count,
        "images_missing_alt": parser.images_missing_alt,
        "has_viewport": parser.has_viewport,
        "og_title": norm_value(parser.og_title),
    }


# ---------------------------------------------------------------------------
# Renderer: records in, HTML out. Attribute order, quote style, tag case and
# element order are all data, so the parser cannot learn one fixture layout.
# ---------------------------------------------------------------------------
def _attr(name: str, value: str, quote: str, upper: bool) -> str:
    if "<" in value or ">" in value or "&" in value or quote in value:
        raise ValueError(f"unsafe attribute value: {value!r}")
    key = name.upper() if upper else name
    return f"{key}={quote}{value}{quote}"


def _text(value: str) -> str:
    if "<" in value or ">" in value or "&" in value:
        raise ValueError(f"unsafe text: {value!r}")
    return value


def render(rec: dict[str, Any]) -> str:
    upper = bool(rec.get("upper"))
    q = rec.get("quote", '"')
    tag = (lambda name: name.upper()) if upper else (lambda name: name)
    head_first = rec.get("attr_order", "name-first") == "name-first"

    def meta(*pairs: tuple[str, str]) -> str:
        attrs = [_attr(k, v, q, upper) for k, v in pairs]
        return f"<{tag('meta')} " + " ".join(attrs) + ">"

    head_parts: dict[str, str] = {}
    if rec.get("title") is not None:
        head_parts["title"] = f"<{tag('title')}>{_text(rec['title'])}</{tag('title')}>"
    if rec.get("description") is not None:
        head_parts["description"] = (
            meta(("name", "description"), ("content", rec["description"]))
            if head_first
            else meta(("content", rec["description"]), ("name", "description"))
        )
    if rec.get("canonical") is not None:
        head_parts["canonical"] = (
            f"<{tag('link')} "
            + _attr("rel", "canonical", q, upper)
            + " "
            + _attr("href", rec["canonical"], q, upper)
            + ">"
        )
    if rec.get("og_title") is not None:
        head_parts["og_title"] = (
            meta(("property", "og:title"), ("content", rec["og_title"]))
            if head_first
            else meta(("content", rec["og_title"]), ("property", "og:title"))
        )
    if rec.get("viewport") is not None:
        head_parts["viewport"] = meta(
            ("name", "viewport"), ("content", rec["viewport"])
        )

    noise = list(rec.get("noise", []))
    order = list(rec.get("order", []))
    lines: list[str] = [x for x in order if x in head_parts]
    for key, value in head_parts.items():
        if key not in lines:
            lines.append(value if False else key)
    rendered_head = [head_parts[key] for key in lines]
    # noise interleaves after the first real head element to break positional guessing
    if noise:
        insert_at = 1 if rendered_head else 0
        rendered_head[insert_at:insert_at] = [
            "<" + tag("meta") + " " + n + ">" if not n.startswith("<") else n
            for n in noise
        ]

    body: list[str] = []
    body.append(
        f"<{tag('p')}>{_text(rec.get('intro', 'Page body text.'))}</{tag('p')}>"
    )
    for paragraph in rec.get("paragraphs", []):
        body.append(f"<{tag('p')}>{_text(paragraph)}</{tag('p')}>")
    for heading in rec.get("h1s", []):
        body.append(f"<{tag('h1')}>{_text(heading)}</{tag('h1')}>")
    for heading in rec.get("h2s", []):
        body.append(f"<{tag('h2')}>{_text(heading)}</{tag('h2')}>")
    for img in rec.get("imgs", []):
        attrs = [_attr("src", img["src"], q, upper)]
        if img.get("alt") is not None:
            attrs.append(_attr("alt", img["alt"], q, upper))
        self_close = " /" if img.get("self_close") else ""
        body.append(
            f"<{tag('div')}><{tag('img')} "
            + " ".join(attrs)
            + self_close
            + f"></{tag('div')}>"
        )

    head_html = "\n".join(rendered_head)
    body_html = "\n".join(body)
    return (
        "<!DOCTYPE html>\n"
        f"<{tag('html')} {_attr('lang', rec.get('lang', 'en'), q, upper)}>\n"
        f"<{tag('head')}>\n{head_html}\n</{tag('head')}>\n"
        f"<{tag('body')}>\n{body_html}\n</{tag('body')}>\n</{tag('html')}>"
    )


def _case(case_id: str, rec: dict[str, Any]) -> dict[str, Any]:
    html = render(rec)
    return {"id": case_id, "input": html, "expected": expected_from_html(html)}


# ---------------------------------------------------------------------------
# Dev split (7 cases, hand-written text, expected parsed from rendered HTML).
# ---------------------------------------------------------------------------
DEV_RECORDS: list[tuple[str, dict[str, Any]]] = [
    (
        "dev-01-complete",
        {
            "title": "Alderwood Kitchen | Handmade Boards",
            "description": "Walnut and maple cutting boards built to last a lifetime.",
            "canonical": "https://alderwoodkitchen.example/boards",
            "og_title": "Alderwood Kitchen Boards",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "description", "canonical", "og_title", "viewport"],
            "h1s": ["Our Boards"],
            "imgs": [
                {
                    "src": "/img/walnut-board.jpg",
                    "alt": "Walnut cutting board on a counter",
                },
                {"src": "/img/grain.jpg"},
                {"src": "/img/logo.png", "alt": "Alderwood Kitchen logo"},
            ],
            "intro": "Small shop, honest wood.",
            "noise": [
                "name=robots content=index,follow",
                "property=og:type content=website",
            ],
        },
    ),
    (
        "dev-02-missing-title",
        {
            "description": "Bike repair and wheel building in one small shop.",
            "canonical": "https://truewheel.example/",
            "og_title": "True Wheel Cycles",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["description", "canonical", "viewport", "og_title"],
            "h1s": ["Bike Repair"],
            "imgs": [
                {"src": "/img/shop.jpg", "alt": "Bike workshop with tools on the wall"}
            ],
            "intro": "Book a tune-up this week.",
        },
    ),
    (
        "dev-03-duplicate-h1",
        {
            "title": "Quarry Stone Tile",
            "description": "Travertine and slate tile for kitchens and baths.",
            "canonical": "https://quarrystone.example/tile",
            "og_title": "Quarry Stone Tile",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "og_title", "canonical", "description", "viewport"],
            "h1s": ["Stone Tile", "Shop All Tile"],
            "h2s": ["Materials"],
            "imgs": [{"src": "/img/slate.jpg", "alt": "Slate tile sample"}],
            "intro": "Samples ship free.",
        },
    ),
    (
        "dev-04-empty-alt",
        {
            "title": "Fernwood Home and Bath",
            "description": "Waffle cotton towels and linen laundry bags.",
            "canonical": "https://fernwoodhome.example/bath",
            "og_title": "Fernwood Home and Bath",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "description", "og_title", "canonical", "viewport"],
            "h1s": ["Bath Linens"],
            "imgs": [
                {"src": "/img/towel.jpg", "alt": ""},
                {"src": "/img/basket.jpg", "alt": "   "},
                {"src": "/img/linen.jpg", "alt": "Linen laundry bag"},
            ],
            "intro": "Soft cotton, woven in small batches.",
        },
    ),
    (
        "dev-05-viewport-absent",
        {
            "title": "Harborline Marine Supply",
            "description": "Dock cleats and marine sealant for salt water.",
            "canonical": "https://harborlinemarine.example/dock",
            "og_title": "Harborline Marine",
            "order": ["title", "canonical", "description", "og_title"],
            "h1s": ["Dock Hardware"],
            "imgs": [
                {"src": "/img/cleat.jpg", "alt": "Stainless dock cleat"},
                {"src": "/img/sealant.jpg", "alt": "Tube of marine sealant"},
            ],
            "intro": "Built for the tide.",
        },
    ),
    (
        "dev-06-og-only",
        {
            "og_title": "Pebble Beach Stationery",
            "order": ["og_title"],
            "h1s": ["Ink and Paper"],
            "imgs": [{"src": "/img/ink.jpg", "alt": "Bottle of fountain pen ink"}],
            "intro": "A small stationery counter.",
        },
    ),
    (
        "dev-07-uppercase",
        {
            "title": "  SignalBox   Electronics  ",
            "description": "Shielded patch cables and tidy cable ties.",
            "canonical": "https://signalbox.example/cables",
            "og_title": "SignalBox Cables",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["description", "title", "viewport", "canonical", "og_title"],
            "h1s": ["Patch Cables"],
            "upper": True,
            "imgs": [
                {"src": "/img/cable.jpg", "alt": "Shielded patch cable"},
                {"src": "/img/tie.jpg"},
            ],
            "intro": "Quiet signal, clean rack.",
        },
    ),
]


# ---------------------------------------------------------------------------
# Heldout split (16 cases, new text, same semantic matrix as dev).
# ---------------------------------------------------------------------------
HELDOUT_RECORDS: list[tuple[str, dict[str, Any]]] = [
    (
        "heldout-01-complete",
        {
            "title": "Beacon Ridge Optics | Precision Scopes",
            "description": "Riflescopes and spotting scopes built for hard weather.",
            "canonical": "https://beaconridge.example/optics",
            "og_title": "Beacon Ridge Optics",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "canonical", "description", "viewport", "og_title"],
            "h1s": ["Precision Optics"],
            "imgs": [
                {"src": "/media/scope.jpg", "alt": "Riflescope on a mount"},
                {"src": "/media/ridge.jpg"},
                {"src": "/media/spotter.jpg", "alt": "Spotting scope on a tripod"},
            ],
            "intro": "Built for the ridge line.",
            "noise": [
                "name=robots content=index,follow",
                "property=og:type content=website",
            ],
        },
    ),
    (
        "heldout-02-complete-single-quotes",
        {
            "title": "Cinderblock Workshop",
            "description": "Canvas tool aprons sewn for daily shop work.",
            "canonical": "https://cinderblock.example/aprons",
            "og_title": "Cinderblock Workshop Aprons",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["canonical", "og_title", "title", "description", "viewport"],
            "quote": "'",
            "attr_order": "content-first",
            "h1s": ["Canvas Aprons"],
            "imgs": [
                {"src": "/media/apron.jpg", "alt": "Canvas tool apron"},
                {"src": "/media/holster.jpg", "alt": "Pencil holster"},
            ],
            "intro": "Sewn in a working shop.",
            "noise": [
                '<link rel="alternate" hreflang="fr" href="https://cinderblock.example/fr/aprons">',
                "name=robots content=index",
            ],
        },
    ),
    (
        "heldout-03-missing-title",
        {
            "description": "Forged bypass pruners with replaceable blades.",
            "canonical": "https://keystonegarden.example/pruners",
            "og_title": "Keystone Garden Supply",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["description", "canonical", "og_title", "viewport"],
            "h1s": ["Bypass Pruners"],
            "imgs": [
                {"src": "/media/pruner.jpg", "alt": "Forged bypass pruner"},
                {"src": "/media/blade.jpg"},
            ],
            "intro": "Spring stock is in.",
        },
    ),
    (
        "heldout-04-missing-title-no-viewport",
        {
            "description": "Beechwood hand planers from a small timber shop.",
            "canonical": "https://marztimber.example/planers",
            "og_title": "Marz Timber",
            "attr_order": "content-first",
            "order": ["og_title", "canonical", "description"],
            "h1s": ["Hand Planers"],
            "imgs": [{"src": "/media/planer.jpg", "alt": "Beechwood hand planer"}],
            "intro": "Timber dried slowly, worked by hand.",
        },
    ),
    (
        "heldout-05-duplicate-h1",
        {
            "title": "Cafe Lumiere Roastery",
            "description": "Ceramic pour-over drippers and glass carafes.",
            "canonical": "https://cafelumiere.example/brew",
            "og_title": "Cafe Lumiere",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "description", "canonical", "viewport", "og_title"],
            "h1s": ["Pour Over", "Brew Gear", "Shop Coffee"],
            "h2s": ["Drippers"],
            "imgs": [
                {"src": "/media/dripper.jpg", "alt": "Ceramic pour-over dripper"},
                {"src": "/media/carafe.jpg", "alt": "Glass serving carafe"},
            ],
            "intro": "Roasted on Tuesdays.",
        },
    ),
    (
        "heldout-06-duplicate-h1-no-viewport",
        {
            "title": "Meadowbrook Apothecary",
            "description": "Cedarwood balms and lip salves in small tins.",
            "canonical": "https://meadowbrook.example/balms",
            "og_title": "Meadowbrook",
            "order": ["canonical", "title", "og_title", "description"],
            "h1s": ["Hand Balm", "Lip Salve"],
            "imgs": [{"src": "/media/tin.jpg", "alt": ""}],
            "intro": "Small batches, plain ingredients.",
        },
    ),
    (
        "heldout-07-empty-alt",
        {
            "title": "Oakcrest Leathercraft",
            "description": "Saddle stitched belts cut and finished by hand.",
            "canonical": "https://oakcrest.example/belts",
            "og_title": "Oakcrest Leathercraft",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "og_title", "description", "canonical", "viewport"],
            "h1s": ["Leather Belts"],
            "imgs": [
                {"src": "/media/belt.jpg", "alt": ""},
                {"src": "/media/edge.jpg", "alt": "   "},
                {"src": "/media/buckle.jpg"},
                {"src": "/media/brass.jpg", "alt": "Brass buckle"},
            ],
            "intro": "Cut from full grain hides.",
        },
    ),
    (
        "heldout-08-empty-alt",
        {
            "title": "Pebble Beach Stationery",
            "description": "Fountain pen ink and blotting paper.",
            "canonical": "https://pebblebeach.example/ink",
            "og_title": "Pebble Beach Ink",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["description", "title", "canonical", "og_title", "viewport"],
            "h1s": ["Ink and Paper"],
            "imgs": [
                {"src": "/media/ink.jpg", "alt": ""},
                {"src": "/media/paper.jpg", "alt": ""},
                {"src": "/media/nib.jpg", "alt": "Steel pen nib"},
            ],
            "intro": "A quiet counter by the pier.",
        },
    ),
    (
        "heldout-09-viewport-absent",
        {
            "title": "Riverbend Tackle",
            "description": "Braided fishing line and swivels for river anglers.",
            "canonical": "https://riverbend.example/line",
            "og_title": "Riverbend Tackle",
            "order": ["title", "description", "og_title", "canonical"],
            "h1s": ["Braided Line"],
            "imgs": [
                {"src": "/media/line.jpg", "alt": "Spool of braided line"},
                {"src": "/media/swivel.jpg"},
            ],
            "intro": "Tested on the bend.",
        },
    ),
    (
        "heldout-10-viewport-empty-content",
        {
            "title": "Timberline Pet Provisions",
            "description": "Rope fetch toys and travel treat tins.",
            "canonical": "https://timberlinepet.example/toys",
            "og_title": "Timberline Pet",
            "viewport": "",
            "order": ["title", "viewport", "description", "canonical", "og_title"],
            "h1s": ["Fetch Toys"],
            "imgs": [{"src": "/media/rope.jpg", "alt": "Rope fetch toy"}],
            "intro": "For dogs that hike.",
        },
    ),
    (
        "heldout-11-og-only",
        {
            "og_title": "Driftwood Surf and Gear",
            "order": ["og_title"],
            "h1s": ["Surf Leashes"],
            "imgs": [{"src": "/media/leash.jpg", "alt": "Neoprene surf leash"}],
            "intro": "Boards and gear near the point.",
        },
    ),
    (
        "heldout-12-og-only",
        {
            "og_title": "Alder and Pine Paper",
            "order": ["og_title"],
            "h1s": ["Notebooks"],
            "imgs": [{"src": "/media/notebook.jpg"}],
            "intro": "Paper goods from a small mill town.",
        },
    ),
    (
        "heldout-13-uppercase",
        {
            "title": "  Granite   Peak  Outfitters ",
            "description": "Merino socks and laces for long trails.",
            "canonical": "https://granitepeak.example/socks",
            "og_title": "Granite Peak Socks",
            "viewport": "width=device-width, initial-scale=1",
            "upper": True,
            "order": ["description", "title", "viewport", "canonical", "og_title"],
            "h1s": ["Merino Socks"],
            "imgs": [
                {"src": "/media/sock.jpg", "alt": "Merino trail sock"},
                {"src": "/media/lace.jpg"},
            ],
            "intro": "Wool from high country flocks.",
        },
    ),
    (
        "heldout-14-uppercase-duplicate-h1-empty-alt",
        {
            "title": "Ironwood Toolworks",
            "description": "Chisel rolls and honing oil for hand tools.",
            "canonical": "https://ironwood.example/tools",
            "og_title": "Ironwood Tools",
            "upper": True,
            "order": ["title", "og_title", "description", "canonical"],
            "h1s": ["Chisel Roll", "Honing Oil"],
            "imgs": [
                {"src": "/media/roll.jpg", "alt": ""},
                {"src": "/media/oil.jpg", "alt": "Bottle of honing oil"},
            ],
            "intro": "Steel and canvas, nothing fancy.",
        },
    ),
    (
        "heldout-15-no-images",
        {
            "title": "Kohi Tea and Matcha",
            "description": "Bamboo whisks and matcha scoops.",
            "canonical": "https://kohitea.example/whisks",
            "og_title": "Kohi Tea",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["canonical", "title", "viewport", "description", "og_title"],
            "h1s": ["Bamboo Whisks"],
            "imgs": [],
            "intro": "Tea tools for daily cups.",
        },
    ),
    (
        "heldout-16-complete-self-closing",
        {
            "title": "Sunburst Lighting",
            "description": "Warm brass desk lamps with filament bulbs.",
            "canonical": "https://sunburst.example/lamps",
            "og_title": "Sunburst Lamps",
            "viewport": "width=device-width, initial-scale=1",
            "order": ["title", "description", "og_title", "canonical", "viewport"],
            "h1s": ["Brass Desk Lamps"],
            "imgs": [
                {
                    "src": "/media/lamp.jpg",
                    "alt": "Brass desk lamp",
                    "self_close": True,
                },
                {"src": "/media/bulb.jpg", "self_close": True},
            ],
            "intro": "Warm light for small rooms.",
            "noise": [
                "name=twitter:card content=summary",
                "name=twitter:description content=Warm brass lamps for desks",
            ],
        },
    ),
]


def _records(split: str) -> list[tuple[str, dict[str, Any]]]:
    if split == "dev":
        return DEV_RECORDS
    if split == "heldout":
        return HELDOUT_RECORDS
    raise ValueError(f"unsupported split: {split!r}")


def generate_cases(split: str) -> list[dict[str, Any]]:
    return [_case(case_id, rec) for case_id, rec in _records(split)]


def write_split(split: str) -> Path:
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    rows = generate_cases(split)
    out = EVALS_DIR / f"{split}.jsonl"
    out.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout", "all"], default="all")
    args = ap.parse_args()
    splits = ["dev", "heldout"] if args.split == "all" else [args.split]
    for split in splits:
        out = write_split(split)
        print(f"wrote {len(generate_cases(split))} {split} cases -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
