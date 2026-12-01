"""Every URL ever published under dbaney.com/p90/ keeps answering. tests/published_urls.txt lists them; each must map
to a file in site/, every page in site/ and every sitemap <loc> must be on the list, and a retired page must be a
redirect stub that carries P90's own share card, because X's crawler reads the tags on the page it lands on and does
not follow a meta refresh. The live read-back is tests/published_urls.py.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from published_urls import CANONICAL, PINNED_X_LINKS, SITE, card_problems, file_for, is_stub, published  # noqa: E402


class PublishedUrlsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.paths = published()

    def test_every_published_path_has_a_file(self) -> None:
        missing = [p for p in self.paths if not file_for(p).is_file()]
        self.assertEqual(missing, [], "these published URLs would 404; add a redirect stub instead of deleting the page")

    def test_list_has_no_duplicates_and_stays_under_p90(self) -> None:
        self.assertEqual(len(self.paths), len(set(self.paths)))
        self.assertEqual([p for p in self.paths if not p.startswith("/p90/")], [])

    def test_every_file_in_site_is_listed(self) -> None:
        listed = {p.rstrip("/") for p in self.paths}
        served = []
        for f in SITE.rglob("*"):
            rel = f.relative_to(SITE).as_posix()
            if f.is_file() and rel != "_headers":
                served.append("/p90/" + rel.removesuffix("index.html"))
        self.assertEqual(sorted(p for p in served if p.rstrip("/") not in listed), [],
                         "a file in site/ is published; add it to tests/published_urls.txt")

    def test_every_sitemap_loc_is_listed(self) -> None:
        locs = re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertTrue(locs)
        self.assertEqual([u for u in locs if u.removeprefix("https://dbaney.com") not in self.paths], [])

    def test_links_from_x_are_listed(self) -> None:
        self.assertEqual([p for p in PINNED_X_LINKS if p not in self.paths], [])

    def test_retired_pages_redirect_with_the_p90_card(self) -> None:
        pages = {p: file_for(p).read_text(encoding="utf-8") for p in self.paths if file_for(p).suffix == ".html"}
        self.assertIn("/p90/live", pages)
        self.assertEqual(card_problems(pages.pop("/p90/"), "/p90/", stub=False), [])
        for path, page in pages.items():
            with self.subTest(path=path):
                self.assertTrue(is_stub(page), "every listed page but /p90/ is a redirect stub")
                self.assertEqual(card_problems(page, path), [])
                self.assertNotIn("<script", page)

    def test_stubs_stay_out_of_the_sitemap(self) -> None:
        locs = re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertEqual(locs, [CANONICAL])
