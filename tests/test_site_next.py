"""Guards for the site/next/ preview: it stays out of search, and it never ships with a change to the live page."""

import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEXT = ROOT / "site" / "next" / "index.html"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def changed_since_main() -> list[str] | None:
    """Paths changed between the merge base with origin/main and the working tree, or None without that ref."""
    base = _git("merge-base", "HEAD", "origin/main")
    if base.returncode != 0:
        return None
    diff = _git("diff", "--name-only", base.stdout.strip())
    untracked = _git("ls-files", "--others", "--exclude-standard")
    return sorted(set(diff.stdout.split()) | set(untracked.stdout.split()))


def head_of(html: str) -> str:
    m = re.search(r"<head>(.*?)</head>", html, re.S | re.I)
    return m.group(1) if m else ""


class SiteNextTest(unittest.TestCase):
    def test_next_page_is_noindex_with_self_canonical(self) -> None:
        head = head_of(NEXT.read_text(encoding="utf-8"))
        self.assertRegex(head, r'<meta name="robots" content="noindex, nofollow">')
        self.assertRegex(head, r'<link rel="canonical" href="https://dbaney\.com/p90/next/">')
        self.assertNotIn("application/ld+json", head)

    def test_next_page_is_in_no_sitemap(self) -> None:
        for sitemap in (ROOT / "site").rglob("sitemap*.xml"):
            self.assertNotIn("/next/", sitemap.read_text(encoding="utf-8"), sitemap)

    def test_change_to_next_page_leaves_live_page_alone(self) -> None:
        changed = changed_since_main()
        if changed is None:
            if os.environ.get("CI"):
                self.fail("origin/main is missing; CI must check out full history (fetch-depth: 0).")
            self.skipTest("origin/main not available")
        if any(p.startswith("site/next/") for p in changed):
            self.assertNotIn("site/index.html", changed, "A change to site/next/ must not also change the live site/index.html.")


if __name__ == "__main__":
    unittest.main()
