"""Pick the first open lane of a task's cascade tier, spend within its budget, and record it.

Every call first reserves its worst-case cost. What happens to that hold depends on
whether the provider could have billed the call: released when it certainly did not,
settled with real usage on success, and kept when nobody can tell.
"""
from __future__ import annotations

import logging
import os
import random
import time
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from p90.factory import providers
from p90.factory.lanes import CLI_PROVIDERS, ConfigError, Lane, LaneConfig, load_lanes, refusal
from p90.factory.ledger import Ledger
from p90.factory.outcomes import failed_models
from p90.factory.providers import ProviderError
from p90.schema import repo_root

LOG = logging.getLogger("p90.factory")
MAX_SERVER_RETRIES = 3
MAX_RATE_RETRIES = 5
MAX_WAIT_SECONDS = 300
DEFAULT_PARK_SECONDS = 3600
FRAMING_TOKENS = 64
FAILURES_BEFORE_ESCALATING = 2
SMOKE_PROMPT = "Reply with the single word OK."
SMOKE_MAX_TOKENS = 16


@dataclass(frozen=True)
class Candidate:
    lane: str
    model: str
    thinking: int = 0


@dataclass(frozen=True)
class Result:
    text: str
    lane: str
    model: str
    cost_usd: Decimal
    tokens_in: int
    tokens_out: int
    tokens_thinking: int
    request_id: str


class RouteError(RuntimeError):
    """No reply. The message holds fixed text only, never provider output."""


class LaneExhausted(RouteError):
    """A lane just ran out for good. Park the work; the next call skips the lane."""

    def __init__(self, lane: str, reason: str):
        super().__init__(f"lane {lane} exhausted: {reason}")
        self.lane, self.reason = lane, reason


class ReplyLost(RouteError):
    """The request went out and no reply came back, so it may be billed. The hold stays for
    `p90 lanes reconcile`, and this route call sends the request nowhere else."""

    def __init__(self, lane: str, hold: str):
        super().__init__(f"reply lost on lane {lane}; hold {hold} stays until reconciled")
        self.lane, self.hold = lane, hold


class NoOpenLane(RouteError):
    """`earliest_reset` is the soonest time a parked candidate lane opens again, if any is parked."""

    def __init__(
        self, task_kind: str, refused: list[tuple[str, str, str, str]], earliest_reset: datetime | None = None,
    ):
        self.refused, self.earliest_reset = refused, earliest_reset
        detail = "; ".join(f"{lane}/{model}: {code} ({reason})" for lane, model, code, reason in refused)
        super().__init__(f"no open lane for {task_kind}: {detail}")


def load_cascade(cfg: LaneConfig, path: Path | None = None) -> dict[str, tuple[tuple[Candidate, ...], ...]]:
    """{task kind: tiers, cheapest first}. The order inside a tier is the preference order."""
    with open(path or repo_root() / "config" / "cascade.toml", "rb") as handle:
        data = tomllib.load(handle)
    try:
        cascade = {
            kind: tuple(tuple(Candidate(**row) for row in tier) for tier in entry["tiers"])
            for kind, entry in data["kinds"].items()
        }
    except (KeyError, TypeError) as exc:
        raise ConfigError(f"Bad cascade: {exc}") from None
    unknown = {c.lane for tiers in cascade.values() for tier in tiers for c in tier} - set(cfg.lanes)
    if unknown:
        raise ConfigError(f"Cascade names unknown lanes: {sorted(unknown)}")
    return cascade


class Router:
    def __init__(
        self,
        cfg: LaneConfig | None = None,
        cascade: dict | None = None,
        ledger: Ledger | None = None,
        *,
        env: Mapping[str, str] | None = None,
        caller: Callable = providers.call,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
    ):
        self.cfg = cfg or load_lanes()
        self.env = os.environ if env is None else env
        self.key_values = self.cfg.secrets(self.env)
        self.cascade = cascade if cascade is not None else load_cascade(self.cfg)
        self.ledger = ledger or Ledger(secrets=self.key_values)
        self.caller, self.now, self.sleep, self.jitter = caller, now, sleep, jitter

    def route(
        self, task_kind: str, prompt: str, max_tokens: int, prefer: str | None = None,
        *, family_id: str = "", stage: str = "",
    ) -> Result:
        """`prefer` (a lane id or a model) moves matches first; it cannot add a candidate."""
        tiers = self.cascade.get(task_kind)
        if not tiers:
            raise RouteError(f"unknown task kind: {task_kind}")
        tier = tiers[self.tier_index(tiers, family_id, stage)]
        candidates = sorted(tier, key=lambda c: prefer not in (c.lane, c.model))
        refused: list[tuple[str, str, str, str]] = []
        for candidate in candidates:
            result = self.attempt(candidate, prompt, max_tokens, refused, family_id=family_id, stage=stage)
            if result:
                return result
        raise NoOpenLane(task_kind, refused, self.earliest_reset({c.lane for c in candidates}))

    def earliest_reset(self, lanes: set[str]) -> datetime | None:
        state, now = self.ledger.state(), self.now()
        times = [t for t in (self.ledger.parked_until(lane, now, state) for lane in lanes) if t]
        return min(times, default=None)

    def tier_index(self, tiers: tuple, family_id: str, stage: str) -> int:
        """Move up only after a tier's models failed the gates twice on this family stage.

        A closed lane never moves the work to a dearer tier.
        """
        if not (family_id and stage):
            return 0
        # The ledger redacts what it writes, so look the ids up the same way.
        failed = failed_models(self.ledger, self.ledger.redact(family_id), self.ledger.redact(stage))
        index = 0
        while index < len(tiers) - 1:
            models = {candidate.model for candidate in tiers[index]}
            if sum(model in models for model in failed) < FAILURES_BEFORE_ESCALATING:
                break
            index += 1
        return index

    def smoke(self, lane_id: str) -> Result:
        """One tiny recorded call on a lane's cheapest model, to prove the lane works."""
        lane = self.cfg.lanes.get(lane_id)
        if lane is None:
            raise RouteError(f"unknown lane: {lane_id}")
        if lane.provider in CLI_PROVIDERS:
            raise RouteError("a command-line lane cannot cap its output, so it gets no smoke call")
        models = list(lane.models) or [""]
        if lane.kind == "credit":
            models.sort(key=lambda m: sum(self.cfg.price(m, self.now()).rates(0, "standard")))
        refused: list[tuple[str, str, str, str]] = []
        result = self.attempt(Candidate(lane_id, models[0]), SMOKE_PROMPT, SMOKE_MAX_TOKENS, refused, stage="smoke")
        if not result:
            raise NoOpenLane("smoke", refused)
        return result

    def worst_case(self, lane: Lane, model: str, prompt: str, output_cap: int) -> Decimal:
        # A token is at least one byte, so the byte length bounds the input tokens.
        tokens_in = len(prompt.encode()) + FRAMING_TOKENS
        return self.cfg.cost(lane, model, tokens_in, output_cap, when=self.now())

    def attempt(
        self, candidate: Candidate, prompt: str, max_tokens: int, refused: list,
        *, family_id: str = "", stage: str = "",
    ) -> Result | None:
        """One candidate: the reply, or None after adding why not to `refused`."""
        if any(value in prompt for value in self.key_values):
            raise RouteError("the prompt contains a credential value; nothing was sent")
        if max_tokens < 1:
            raise RouteError("max_tokens must be positive")
        lane, model = self.cfg.lanes[candidate.lane], candidate.model

        def no(code: str, reason: str) -> None:
            LOG.info("lane %s model %s skipped: %s", lane.id, model, code)
            refused.append((lane.id, model, code, reason))

        static = refusal(lane, model, committed=Decimal(0), worst=Decimal(0), now=self.now())
        if static:
            return no(*static)
        missing = [n for n in (lane.key_env, lane.account_env) if n and not self.env.get(n)]
        if missing:
            return no("no_key", f"{', '.join(missing)} is not set")
        output_cap = max_tokens + candidate.thinking
        worst = self.worst_case(lane, model, prompt, output_cap)
        meta = {"family_id": family_id, "stage": stage}
        hold, why = self.ledger.reserve(lane, model, worst, now=self.now(), **meta)
        if why:
            return no(*why)

        retries = {"rate_limit": 0, "server": 0}
        while True:
            try:
                reply = self.caller(
                    lane, model, prompt, output_cap=output_cap, thinking=candidate.thinking,
                    env=self.env, secrets=self.key_values,
                )
                break
            except ProviderError as error:
                if error.kind == "exhausted":
                    self.ledger.mark_exhausted(lane.id, error.reason, now=self.now())
                    self.ledger.release(hold)
                    raise LaneExhausted(lane.id, error.reason) from None
                if error.kind == "usage_limit" or (
                    error.kind == "rate_limit" and (error.retry_after or 0) > MAX_WAIT_SECONDS
                ):
                    # Not billed: the provider refused before doing the work.
                    until = self.now() + timedelta(seconds=error.retry_after or DEFAULT_PARK_SECONDS)
                    self.ledger.park(lane.id, until, error.reason)
                    self.ledger.release(hold)
                    return no("parked", f"{error.kind}; parked until {until.isoformat()}")
                if error.kind == "timeout" or error.maybe_billed:
                    # Sent and maybe billed: never resent, never released, never bought again
                    # from the next lane in this call. The caller decides when to try again.
                    raise ReplyLost(lane.id, hold) from None
                if not self._wait_to_retry(lane, error, retries):
                    self.ledger.release(hold)
                    return no(error.kind, error.reason)
            except Exception as exc:  # unknown outcome: keep the hold, drop the message
                raise RouteError(f"{lane.id} call failed: {type(exc).__name__}") from None

        usage = (reply.tokens_in, reply.tokens_out, reply.tokens_thinking)
        # Priced on the day the hold was taken, so a reply landing after a price change keeps its price.
        stamp = self.ledger.state()["holds"].get(hold, {}).get("ts")
        priced = datetime.fromisoformat(stamp) if stamp else self.now()
        # A paid reply without usage numbers is charged at the worst case.
        cost = self.cfg.cost(lane, model, *usage, when=priced) if any(usage) else worst
        if cost > worst:
            # The provider's own usage is what was billed, so it is recorded, never hidden; the
            # lane's next reserve then sees the overrun and refuses.
            LOG.warning("lane %s model %s: billed %s, above the hold of %s", lane.id, model, cost, worst)
        self.ledger.settle(
            hold, lane=lane.id, model=model, mode="standard", cost_usd=cost, tokens_in=reply.tokens_in,
            tokens_out=reply.tokens_out, tokens_thinking=reply.tokens_thinking,
            request_id=reply.request_id, ts=self.now(), over_hold=True, **meta,
        )
        return Result(reply.text, lane.id, model, cost, *usage, reply.request_id)

    def _wait_to_retry(self, lane: Lane, error: ProviderError, retries: dict[str, int]) -> bool:
        """Sleep and return True when the same call may be tried again."""
        if error.kind not in ("rate_limit", "server", "network"):
            return False
        slot = "rate_limit" if error.kind == "rate_limit" else "server"
        limit = MAX_RATE_RETRIES if slot == "rate_limit" else MAX_SERVER_RETRIES
        if retries[slot] >= limit:
            return False
        base = error.retry_after if error.retry_after is not None else 2.0 ** retries[slot]
        if base > MAX_WAIT_SECONDS:
            return False
        retries[slot] += 1
        wait = base + self.jitter() * min(max(base * 0.1, 0.5), 3.0)
        LOG.info("lane %s: %s, retry %d in %.1f s", lane.id, error.kind, retries[slot], wait)
        self.sleep(wait)
        return not (lane.not_after and self.now() >= lane.not_after)


def route(task_kind: str, prompt: str, max_tokens: int, prefer: str | None = None, **context: str) -> Result:
    return Router().route(task_kind, prompt, max_tokens, prefer, **context)
