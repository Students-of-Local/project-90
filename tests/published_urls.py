"""The URLs ever published under dbaney.com/p90/ (tests/published_urls.txt) and how to check them.

tests/test_site_urls.py checks the list against site/ in CI. After a deploy, read every path back from the live site
the way X's crawler fetches it (a 404 fails, and so does a redirect stub without P90's share card):
    python3 tests/published_urls.py https://dbaney.com [--fresh]
"""

from __future__ import annotations

import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
LIST = Path(__file__).with_name("published_urls.txt")
CANONICAL = "https://dbaney.com/p90/"
CARD = "https://dbaney.com/p90/social-card.png"
PINNED_X_LINKS = ["/p90/live"]


def published() -> list[str]:
    lines = LIST.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def file_for(path: str) -> Path:
    rel = path.removeprefix("/p90/")
    if rel == "" or rel.endswith("/") or "." not in rel.rsplit("/", 1)[-1]:
        return SITE / rel.rstrip("/") / "index.html" if rel else SITE / "index.html"
    return SITE / rel


def card_problems(page: str, path: str, stub: bool = True) -> list[str]:
    """What a page is missing: P90's share card, and for a redirect stub also noindex, canonical and a refresh to /p90/."""
    tag = lambda attr, name: (re.search(rf'<meta {attr}="{re.escape(name)}" content="([^"]*)"', page) or [None, None])[1]
    if file_for(path).name == "index.html" and not path.endswith("/"):
        path += "/"  # GitHub Pages answers /p90/live with a 301 to /p90/live/, so the refresh resolves from there.
    refresh = tag("http-equiv", "refresh") or ""
    target = urllib.parse.urljoin("https://dbaney.com" + path, refresh.partition("url=")[2])
    want = {} if not stub else {
        "robots noindex": (tag("name", "robots") or "").startswith("noindex"),
        "canonical /p90/": f'<link rel="canonical" href="{CANONICAL}">' in page,
        f"refresh to /p90/ (got {target})": target == CANONICAL,
    }
    want |= {
        "og:title names P90": "P90" in (tag("property", "og:title") or ""),
        "og:image is the P90 card": tag("property", "og:image") == CARD,
        "twitter:card summary_large_image": tag("name", "twitter:card") == "summary_large_image",
        "twitter:image is the P90 card": tag("name", "twitter:image") == CARD,
    }
    return [k for k, ok in want.items() if not ok]


def is_stub(page: str) -> bool:
    return 'http-equiv="refresh"' in page


def check_live(base: str, fresh: bool = False) -> int:
    """Fetch every listed path as X's crawler does and print one line each. Returns the number of failures.

    Every HTML page must carry P90's card; every one that does not land on /p90/ must be a redirect stub. The edge cache can keep a
    404 for a while after a deploy, so each line shows cf-cache-status, and --fresh adds a query string that skips
    the edge and reads the origin."""
    failures, stamp = 0, str(int(time.time()))
    host = urllib.parse.urlparse(base).netloc
    for path in published():
        url = base.rstrip("/") + path + (f"?fresh={stamp}" if fresh else "")
        req = urllib.request.Request(url, headers={"User-Agent": "Twitterbot/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                status, final, body, cache = resp.status, resp.url, resp.read(), resp.headers.get("cf-cache-status")
        except urllib.error.HTTPError as e:
            status, final, body, cache = e.code, url, b"", e.headers.get("cf-cache-status")
        except (urllib.error.URLError, OSError) as e:
            failures += 1
            print(f"FAIL --- {path} ({e})")
            continue
        landed = urllib.parse.urlparse(final)
        ok, note = 200 <= status < 400, ""
        if ok and (landed.netloc != host or not landed.path.startswith("/p90/")):
            ok, note = False, "redirected off /p90/"
        elif ok and file_for(path).suffix == ".html":
            page = body.decode("utf-8", "replace")
            # The dbaney.com worker 301s /p90/live to /p90/#live; landing on /p90/ itself is fine and gets /p90/'s card check.
            problems = card_problems(page, landed.path, stub=landed.path != "/p90/")
            ok, note = not problems, "card ok" if not problems else "missing: " + ", ".join(problems)
        failures += not ok
        where = f" -> {final}" if final != url else ""
        print(f"{'PASS' if ok else 'FAIL'} {status} {path}{where} [edge {cache or '-'}]" + (f" ({note})" if note else ""))
    return failures


if __name__ == "__main__":
    args = sys.argv[1:]
    fresh = "--fresh" in args
    args = [a for a in args if a != "--fresh"]
    if len(args) != 1:
        sys.exit("usage: python3 tests/published_urls.py https://dbaney.com [--fresh]")
    sys.exit(1 if check_live(args[0], fresh) else 0)
