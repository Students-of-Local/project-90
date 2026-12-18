"""Guards for the published page at site/index.html (https://dbaney.com/p90/), the retired
site/next/ preview, the sitemap, and the numbers `p90 build-site` bakes into the page."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.security import scan_session  # noqa: E402
from p90.catalog import (  # noqa: E402
    _stamp_index_html,
    build_catalog,
    build_site,
    collect_latest_results,
    data_as_of,
)

SITE = ROOT / "site"
CANONICAL = "https://dbaney.com/p90/"
# House identifiers and personal names that must never appear on a project-90 page.
FORBIDDEN = re.compile(r"donovan|baney75|parish1|rectory1|chapel1|magnus|polycarp|helives|gannon|\"Person\"", re.I)


def head_of(page: str) -> str:
    m = re.search(r"<head>(.*?)</head>", page, re.S | re.I)
    return m.group(1) if m else ""


def baked(page: str) -> dict:
    m = re.search(r'<script type="application/json" id="p90-build">(.*?)</script>', page, re.S)
    return json.loads(m.group(1)) if m else {}


class PublishedPageTest(unittest.TestCase):
    page = (SITE / "index.html").read_text(encoding="utf-8")

    def test_page_is_indexable_with_canonical_p90(self) -> None:
        head = head_of(self.page)
        self.assertNotIn("noindex", self.page)
        self.assertRegex(head, r'<meta name="robots" content="index, follow, max-image-preview:large">')
        self.assertIn(f'<link rel="canonical" href="{CANONICAL}">', head)
        self.assertIn(f'<meta property="og:url" content="{CANONICAL}">', head)
        self.assertNotIn("/p90/next/", self.page)

    def test_page_keeps_search_and_share_tags(self) -> None:
        head = head_of(self.page)
        self.assertRegex(head, r"<title>Project 90 \(P90\)[^<]+</title>")
        self.assertRegex(head, r'<meta name="description" content="[^"]{80,}">')
        for prop in ("og:title", "og:description", "og:image", "og:image:alt", "og:site_name", "og:type"):
            self.assertRegex(head, rf'<meta property="{re.escape(prop)}" content="[^"]+">', prop)
        for name in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"):
            self.assertRegex(head, rf'<meta name="{re.escape(name)}" content="[^"]+">', name)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', head, re.S).group(1))
        types = [node["@type"] for node in ld["@graph"]]
        self.assertIn("SoftwareApplication", types)
        self.assertNotIn("Person", types)
        self.assertTrue((SITE / "social-card.png").is_file())

    def test_page_has_no_personal_names_or_house_identifiers(self) -> None:
        self.assertIsNone(FORBIDDEN.search(self.page), FORBIDDEN.search(self.page))
        self.assertIsNone(FORBIDDEN.search((SITE / "next" / "index.html").read_text(encoding="utf-8")))

    def test_page_loads_no_retired_assets(self) -> None:
        for ref in re.findall(r'(?:src|href)="(\./[^"?#]+)', self.page):
            self.assertTrue((SITE / ref[2:]).is_file(), f"{ref} is missing from site/")
        self.assertNotIn("app.js", self.page)
        self.assertFalse((SITE / "app.js").exists())

    def test_committed_page_shows_the_registry_numbers(self) -> None:
        cat = build_catalog(ROOT)
        s = cat["stats"]
        self.assertIn(f'id="b-skills">{s["certified_skills"]:,}</dd>', self.page)
        self.assertIn(f'id="b-trials">{s["total_blind_trials"]:,}</dd>', self.page)
        self.assertIn(f'id="b-failures">{s["total_blind_failures"]:,} failure', self.page)
        self.assertIn(f'id="b-cases">{s["total_unique_heldout_cases"]:,} unique held-out cases', self.page)
        self.assertIn(f'id="b-build">{cat["build_id"]}</span>', self.page)
        b = baked(self.page)
        self.assertEqual(b["certified_skills"], s["certified_skills"])
        self.assertEqual(b["total_blind_trials"], s["total_blind_trials"])
        self.assertEqual(b["total_unique_heldout_cases"], s["total_unique_heldout_cases"])
        self.assertEqual(b["tiers"], s["tiers"])
        self.assertEqual(b["build_id"], cat["build_id"])
        self.assertEqual(b["data_as_of_utc"], data_as_of(collect_latest_results(ROOT)))


class RetiredPreviewTest(unittest.TestCase):
    def test_next_redirects_to_p90_and_stays_out_of_search(self) -> None:
        page = (SITE / "next" / "index.html").read_text(encoding="utf-8")
        head = head_of(page)
        self.assertRegex(head, r'<meta name="robots" content="noindex[^"]*">')
        self.assertIn(f'<link rel="canonical" href="{CANONICAL}">', head)
        self.assertIn('<meta http-equiv="refresh" content="0; url=../">', head)
        self.assertIn('<a href="../">', page)
        self.assertNotIn("<script", page)

    def test_sitemap_lists_p90_and_never_next(self) -> None:
        sitemaps = list(SITE.rglob("sitemap*.xml"))
        self.assertEqual([p.name for p in sitemaps], ["sitemap.xml"])
        locs = re.findall(r"<loc>([^<]+)</loc>", sitemaps[0].read_text(encoding="utf-8"))
        self.assertEqual(locs, [CANONICAL])


class StampingTest(unittest.TestCase):
    STATS = {"certified_skills": 1234, "total_blind_trials": 5678, "total_blind_failures": 1}

    def test_stamping_fills_numbers_and_is_idempotent(self) -> None:
        template = (SITE / "index.html").read_text(encoding="utf-8")
        once = _stamp_index_html(template, stats=self.STATS, build_id="abcdef012345", as_of_utc="2027-02-03T04:05:06Z")
        twice = _stamp_index_html(once, stats=self.STATS, build_id="abcdef012345", as_of_utc="2027-02-03T04:05:06Z")
        self.assertEqual(once, twice)
        self.assertIn('id="b-skills">1,234</dd>', once)
        self.assertIn('id="b-trials">5,678</dd>', once)
        self.assertIn('id="b-failures">1 failure on held-out gates</dd>', once)
        self.assertIn('<span class="mono" id="b-build">abcdef012345</span>', once)
        self.assertIn('<time id="b-asof" datetime="2027-02-03T04:05:06Z">Feb 3, 2027, 04:05 UTC</time>', once)
        self.assertIn('href="./favicon.svg?v=abcdef012345"', once)
        self.assertEqual(baked(once), {
            "build_id": "abcdef012345", "data_as_of_utc": "2027-02-03T04:05:06Z",
            "certified_skills": 1234, "total_blind_trials": 5678, "total_blind_failures": 1,
        })
        # Restamping with new numbers replaces the old ones instead of adding to them.
        again = _stamp_index_html(once, stats={**self.STATS, "certified_skills": 9}, build_id="0123456789ab", as_of_utc=None)
        self.assertIn('id="b-skills">9</dd>', again)
        self.assertNotIn("abcdef012345", again)
        self.assertIn('<time id="b-asof" datetime="">no results yet</time>', again)

    def test_stamping_refuses_a_page_without_the_slots(self) -> None:
        with self.assertRaises(ValueError):
            _stamp_index_html("<html><body></body></html>", stats=self.STATS, build_id="x", as_of_utc=None)

    @scan_session()
    def test_build_site_twice_writes_identical_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            build_site(ROOT, out_dir=out, git_sha="1" * 40)
            first = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
            build_site(ROOT, out_dir=out, git_sha="1" * 40)
            second = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
            self.assertEqual(first.keys(), second.keys())
            for name in first:
                self.assertEqual(first[name], second[name], name)
            self.assertIn("sitemap.xml", first)

    def test_nav_jumps_land_below_the_sticky_header(self) -> None:
        # The header is sticky at every viewport width (65px tall); scroll-padding-top must clear it.
        page = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertRegex(page, r"\.top \{\s*position: sticky; top: 0;")
        pad = re.search(r"html \{[^}]*scroll-padding-top: (\d+)px;", page)
        self.assertIsNotNone(pad, "html must set scroll-padding-top for the sticky header")
        self.assertGreaterEqual(int(pad.group(1)), 72)

    def test_connect_section_exposes_multi_client_pickup_modes(self) -> None:
        page = (SITE / "index.html").read_text(encoding="utf-8")
        for token in (
            'data-client="agent"',
            'data-client="gemini"',
            'data-client="mcp"',
            'data-client="bot"',
            "https://dbaney.com/p90/api/desk/guide",
            "/desk/claim",
        ):
            self.assertIn(token, page)


if __name__ == "__main__":
    unittest.main()
