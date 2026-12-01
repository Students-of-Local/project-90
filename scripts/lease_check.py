#!/usr/bin/env python3
"""Check that a pull request's Lease: trailer names a live lease held by the PR author.

Contributors lease a desk unit from the public hub, then put `Lease: <lease_id>` in the
trailer paragraph of their commits. CI runs this script with the PR author's login and the
PR's commit messages. It runs no model and no certification.

Exit codes: 0 pass (or no lease claimed), 1 a lease rule failed, 2 the hub could not be
read (fail closed; re-run the job).

The hub's lease view is {lease_id, unit_id, login, expires_utc, active}. It names no skill
id, so this script checks the holder only and cannot check which skills the PR touches.

Standard library only.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_HUB = "https://dbaney.com/p90/api"
TIMEOUT_S = 10.0
RETRIES = 2
BACKOFF_S = 1.0

LEASE_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
TRAILER_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9-]*)[ \t]*:[ \t]*(.*?)[ \t]*$")
COMMIT_SEP = "\x00"

OK, FAIL, UNAVAILABLE = 0, 1, 2
MSG_NONE = "no lease claimed"
MSG_MANY = "one lease per PR"
MSG_BAD_ID = "invalid lease id: a lease id is 1 to 64 letters, digits or hyphens"
MSG_NOT_FOUND = "lease not found"
MSG_EXPIRED = "lease expired"
MSG_OTHER = "lease is held by another account"
MSG_UNAVAILABLE = "hub unavailable; re-run the job"


class HubUnavailable(Exception):
    pass


class LeaseNotFound(Exception):
    pass


def split_commits(text: str) -> list[str]:
    """Commit messages separated by NUL (git log --format=%B%x00); no NUL means one message."""
    return [m for m in text.split(COMMIT_SEP) if m.strip()]


def trailer_block(message: str) -> list[str]:
    """Lines of the message's trailer paragraph, or [] when it has none.

    Like git: the trailer block is the last paragraph, never the subject paragraph, and
    every line in it is a `Key: value` trailer or an indented continuation of one.
    """
    paragraphs: list[list[str]] = []
    current: list[str] = []
    for line in message.replace("\r\n", "\n").split("\n"):
        if line.strip():
            current.append(line)
        elif current:
            paragraphs.append(current)
            current = []
    if current:
        paragraphs.append(current)
    if len(paragraphs) < 2:
        return []
    last = paragraphs[-1]
    for i, line in enumerate(last):
        if line[:1] in (" ", "\t"):
            if i == 0:
                return []
            continue
        if not TRAILER_RE.match(line):
            return []
    return last


def lease_ids(text: str) -> list[str]:
    """Distinct Lease: trailer values across all commits, in first-seen order."""
    seen: list[str] = []
    for message in split_commits(text):
        for line in trailer_block(message):
            m = TRAILER_RE.match(line)
            if m and m.group(1).lower() == "lease" and m.group(2) not in seen:
                seen.append(m.group(2))
    return seen


def fetch_lease(hub: str, lease_id: str, *, timeout: float = TIMEOUT_S,
                retries: int = RETRIES, backoff: float = BACKOFF_S) -> dict:
    url = f"{hub.rstrip('/')}/desk/lease/{urllib.parse.quote(lease_id, safe='')}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "p90-lease-check"})
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(backoff * (2 ** (attempt - 1)))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
        except urllib.error.HTTPError as err:
            err.close()
            if err.code == 404:
                raise LeaseNotFound() from None
            if err.code < 500:
                raise HubUnavailable() from None
            continue
        except (OSError, http.client.HTTPException):
            continue
        try:
            data = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            raise HubUnavailable() from None
        if (not isinstance(data, dict) or not isinstance(data.get("login"), str)
                or not isinstance(data.get("active"), bool) or data.get("lease_id") != lease_id):
            raise HubUnavailable()
        return data
    raise HubUnavailable()


def check(author: str, commits_text: str, hub: str = DEFAULT_HUB, **fetch_opts) -> tuple[int, str]:
    ids = lease_ids(commits_text)
    if not ids:
        return OK, MSG_NONE
    if len(ids) > 1:
        return FAIL, f"{MSG_MANY}: found {len(ids)} lease ids"
    lease_id = ids[0]
    if not LEASE_ID_RE.match(lease_id):
        return FAIL, MSG_BAD_ID
    try:
        lease = fetch_lease(hub, lease_id, **fetch_opts)
    except LeaseNotFound:
        return FAIL, f"{MSG_NOT_FOUND}: {lease_id}"
    except HubUnavailable:
        return UNAVAILABLE, MSG_UNAVAILABLE
    if not lease["active"]:
        return FAIL, f"{MSG_EXPIRED}: {lease_id}"
    holder = lease["login"]
    if holder.lower() != author.lower():
        return FAIL, f"{MSG_OTHER}: lease {lease_id} is held by {holder}, PR author is {author}"
    return OK, f"lease {lease_id} is held by the PR author {author}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--author", required=True, help="PR author's GitHub login")
    parser.add_argument("--commits-file", required=True, help="commit messages, NUL separated (git log --format=%%B%%x00)")
    parser.add_argument("--hub", default=DEFAULT_HUB, help=f"hub API base (default {DEFAULT_HUB})")
    args = parser.parse_args(argv)
    with open(args.commits_file, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    code, message = check(args.author, text, args.hub)
    print(f"lease check: {message}", file=sys.stdout if code == OK else sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
