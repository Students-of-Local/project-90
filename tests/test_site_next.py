"""Guards for the site/next/ preview: it stays out of search, and it never ships with a change to the live page."""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEXT = ROOT / "site" / "next" / "index.html"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def changed_since_main() -> list[str] | None:
    """Paths changed between `git merge-base origin/main HEAD` and the working tree, or None without origin/main."""
    if _git("rev-parse", "--verify", "--quiet", "origin/main").returncode != 0:
        return None
    base = _git("merge-base", "origin/main", "HEAD")
    if base.returncode != 0:
        return None
    diff = _git("diff", "--name-only", base.stdout.strip())
    untracked = _git("ls-files", "--others", "--exclude-standard")
    return sorted(set(diff.stdout.split()) | set(untracked.stdout.split()))


def live_page_files() -> set[str]:
    """site/index.html, site/app.js and every local file site/index.html loads (src and href), as repo paths."""
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    files = {"site/index.html", "site/app.js"}
    for ref in re.findall(r'(?:src|href)="([^"]+)"', html):
        if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", ref, re.I):
            continue
        rel = ref.split("#")[0].split("?")[0]
        target = (ROOT / "site" / rel).resolve()
        if target.is_relative_to(ROOT / "site") and target.is_file():
            files.add(target.relative_to(ROOT).as_posix())
    return files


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

    def test_live_page_files_cover_what_index_loads(self) -> None:
        files = live_page_files()
        for f in ("site/index.html", "site/app.js", "site/logo.svg", "site/favicon.svg"):
            self.assertIn(f, files)
        self.assertFalse(any(f.startswith("site/next/") for f in files))

    def test_change_to_next_page_leaves_live_page_alone(self) -> None:
        changed = changed_since_main()
        if changed is None:
            self.skipTest("origin/main is not available, so there is no merge base to diff against. "
                          "Run `git fetch origin main` (CI checks out with fetch-depth: 0).")
        if any(p.startswith("site/next/") for p in changed):
            touched = sorted(live_page_files() & set(changed))
            self.assertEqual(touched, [], "A change to site/next/ must not also change the live page or what it loads.")

if __name__ == "__main__":
    unittest.main()
