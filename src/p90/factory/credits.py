"""The credits post: every lane's spend and state, and the queue counts, for the live board.

It goes to the site's credits endpoint with the admin bearer from the environment, which
`pass-cli run` fills. Stage events still go to the agent webhook.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Mapping
from datetime import datetime, timezone

from p90.catalog import SITE_URL
from p90.factory.lanes import LaneConfig
from p90.factory.ledger import Ledger, lane_status
from p90.webhook import _SEND_ERRORS, _checked_bearer, _format_http_error, _post_json, validate_webhook_url

LOG = logging.getLogger("p90.factory")
ADMIN_ENV = "P90_ADMIN_TOKEN"  # the variable's name; its value only ever comes from the environment
URL_ENV = "P90_CREDITS_URL"
DEFAULT_URL = SITE_URL.rstrip("/") + "/api/credits"
INTERVAL_SECONDS = 60.0
DEADLINE_SECONDS = 15.0
# The board knows three states. A lane past its end date is as closed as a spent one.
BOARD_STATE = {"open": "open", "parked": "parked", "exhausted": "exhausted", "expired": "exhausted"}


def _utc(when: datetime | None) -> str | None:
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if when else None


def credits_body(cfg: LaneConfig, ledger: Ledger, counts: Mapping[str, int], now: datetime) -> dict:
    """The exact body the credits endpoint takes. Disabled lanes are left out."""
    lanes = []
    for row in lane_status(cfg, ledger, now):
        if row["state"] == "disabled":
            continue
        lane = cfg.lanes[row["lane"]]
        lanes.append({
            "id": lane.id,
            "label": lane.label or lane.id,
            "kind": lane.kind,
            "spent_usd": float(row["spent"]),
            "cap_usd": float(lane.budget_usd) if lane.kind == "credit" else None,
            "expires_utc": _utc(lane.not_after),
            "state": BOARD_STATE[row["state"]],
            "parked_until_utc": _utc(row["parked_until"]),
        })
    queue = {status: int(counts.get(status, 0)) for status in ("queued", "running", "done", "failed")}
    return {"as_of_utc": _utc(now), "lanes": lanes, "queue": queue}


class CreditsEmitter:
    """Posts the credits body at start and every `interval` seconds until stopped."""

    def __init__(self, queue, *, interval: float = INTERVAL_SECONDS) -> None:
        self.queue = queue
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def url() -> str:
        return validate_webhook_url(os.environ.get(URL_ENV) or DEFAULT_URL)

    def start(self) -> bool:
        """False, and nothing is posted, when no admin bearer is set."""
        bearer = (os.environ.get(ADMIN_ENV) or "").strip()
        if not bearer:
            LOG.info("credits not posted: %s is unset", ADMIN_ENV)
            return False
        try:
            url, bearer = self.url(), _checked_bearer(bearer, ADMIN_ENV)
        except ValueError as exc:
            LOG.warning("credits not posted: %s", exc)
            return False
        self._thread = threading.Thread(target=self._work, args=(url, bearer), name="p90-credits", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        stop_all(self)

    def _work(self, url: str, bearer: str) -> None:
        while True:
            self.post(url, bearer)
            if self._stop.wait(self.interval):
                return

    def post(self, url: str, bearer: str) -> None:
        try:
            body = credits_body(self.queue.cfg, self.queue.ledger, self.queue.counts(), self.queue.now())
            _post_json(url, bearer, body, DEADLINE_SECONDS, DEADLINE_SECONDS)
        except _SEND_ERRORS as exc:
            LOG.warning("credits not posted: %s", _format_http_error(exc))
        except Exception as exc:  # the poster never stops the work, and its message may carry a value
            LOG.warning("credits not posted: %s", type(exc).__name__)


def stop_all(*posters) -> None:
    """Signals every poster first, then joins them all against one shared deadline."""
    for poster in posters:
        poster._stop.set()
    end = time.monotonic() + DEADLINE_SECONDS
    for poster in posters:
        if poster._thread:
            poster._thread.join(max(0.0, end - time.monotonic()))
