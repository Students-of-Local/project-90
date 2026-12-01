#!/usr/bin/env python3
"""Check that a pull request's Lease: trailer names a live lease held by the PR author.

Contributors lease a desk unit from the public hub, then put `Lease: <lease_id>` in the
trailer paragraph of their commits. CI runs this script with the PR author's login and the
PR's commit messages. It runs no model and no certification.

Trailers are read by `git interpret-trailers`, so this gate sees the same Lease: value
that any git-based reader sees.

A lease counts when its holder is the PR author and it was live when the PR was opened:
`expires_utc` is later than `--opened-at`. A lease that expired after that still counts,
so a PR that outlives its 48 hour lease can go green again. A lease that is inactive while
`expires_utc` is still ahead was released early, and fails.

Exit codes: 0 pass (or no lease claimed), 1 a lease rule failed, 2 the hub or git could
not be read (fail closed; re-run the job).

The hub's lease view is {lease_id, unit_id, login, expires_utc, active}. It names no skill
id, so this script checks the holder only and cannot check which skills the PR touches.

Standard library only.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
from datetime import datetime, timezone
import urllib.parse
import urllib.request

DEFAULT_HUB = "https://dbaney.com/p90/api"
TIMEOUT_S = 10.0
RETRIES = 2
BACKOFF_S = 1.0

LEASE_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
COMMIT_SEP = "\x00"

OK, FAIL, UNAVAILABLE = 0, 1, 2
MSG_NONE = "no lease claimed"
MSG_MANY = "one lease per PR"
MSG_BAD_ID = "invalid lease id: a lease id is 1 to 64 letters, digits or hyphens"
MSG_NOT_FOUND = "lease not found"
MSG_EXPIRED = "lease expired"
MSG_RELEASED = "lease released"
MSG_OPENED_AT = "--opened-at must be the PR's opening time in ISO 8601 with a time zone"
MSG_OTHER = "lease is held by another account"
MSG_UNAVAILABLE = "hub unavailable; re-run the job"
MSG_NO_GIT = "git interpret-trailers failed; re-run the job"


class HubUnavailable(Exception):
    pass


class LeaseNotFound(Exception):
    pass


class TrailerParseError(Exception):
    pass


def split_commits(text: str) -> list[str]:
    """Commit messages separated by NUL (git log --format=%B%x00); no NUL means one message."""
    return [m for m in text.split(COMMIT_SEP) if m.strip()]


def git_trailers(message: str) -> list[tuple[str, str]]:
    """(key, value) trailers of one commit message, as git reads them.

    `--no-divider` matches how `git log` reads a commit: a `---` line is prose, not the
    start of a patch. Global and system git config are ignored so they can't change the
    trailer rules.
    """
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    try:
        proc = subprocess.run(
            ["git", "interpret-trailers", "--parse", "--unfold", "--no-divider"],
            input=message, capture_output=True, text=True, env=env, cwd=os.path.abspath(os.sep),
            timeout=30, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        raise TrailerParseError() from None
    out = []
    for line in proc.stdout.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            out.append((key.strip(), value.strip()))
    return out


def lease_ids(text: str) -> list[str]:
    """Distinct Lease: trailer values across all commits, in first-seen order."""
    seen: list[str] = []
    for message in split_commits(text):
        for key, value in git_trailers(message):
            if key.lower() == "lease" and value not in seen:
                seen.append(value)
    return seen


def parse_time(value: object) -> datetime | None:
    """An ISO 8601 time with a time zone, or None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else None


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
                or not isinstance(data.get("active"), bool) or data.get("lease_id") != lease_id
                or parse_time(data.get("expires_utc")) is None):
            raise HubUnavailable()
        return data
    raise HubUnavailable()


def check(author: str, commits_text: str, opened_at: str | None, hub: str = DEFAULT_HUB, *,
          now: datetime | None = None, **fetch_opts) -> tuple[int, str]:
    opened = parse_time(opened_at)
    if opened is None:
        return FAIL, MSG_OPENED_AT
    try:
        ids = lease_ids(commits_text)
    except TrailerParseError:
        return UNAVAILABLE, MSG_NO_GIT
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
    expires = parse_time(lease["expires_utc"])
    if expires <= opened:
        return FAIL, f"{MSG_EXPIRED}: {lease_id} expired before the PR was opened"
    if not lease["active"] and expires > (now or datetime.now(timezone.utc)):
        return FAIL, f"{MSG_RELEASED}: {lease_id} was released before it expired"
    holder = lease["login"]
    if holder.lower() != author.lower():
        return FAIL, f"{MSG_OTHER}: lease {lease_id} is held by {holder}, PR author is {author}"
    return OK, f"lease {lease_id} is held by the PR author {author}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--author", required=True, help="PR author's GitHub login")
    parser.add_argument("--commits-file", required=True, help="commit messages, NUL separated (git log --format=%%B%%x00)")
    parser.add_argument("--opened-at", help="when the PR was opened, ISO 8601 (github.event.pull_request.created_at)")
    parser.add_argument("--hub", default=DEFAULT_HUB, help=f"hub API base (default {DEFAULT_HUB})")
    args = parser.parse_args(argv)
    with open(args.commits_file, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    code, message = check(args.author, text, args.opened_at, args.hub)
    print(f"lease check: {message}", file=sys.stdout if code == OK else sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
