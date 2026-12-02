"""Pick the first open lane of a task's cascade tier, spend within its budget, and record it.

Every call first reserves its worst-case cost. What happens to that hold depends on
whether the provider could have billed the call: released when it certainly did not,
settled with real usage on success, and kept when nobody can tell.
"""
from __future__ import annotations

import hashlib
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

from p90.factory import providers, sdk_providers
from p90.factory.lanes import CLI_PROVIDERS, ConfigError, Lane, LaneConfig, load_lanes, refusal
from p90.factory.ledger import Ledger
from p90.factory.outcomes import failed_models, stage_health
from p90.factory.providers import ProviderError
from p90.schema import repo_root

LOG = logging.getLogger("p90.factory")
BATCH_PROVIDERS = ("anthropic", "gemini")  # half-price batch APIs
MAX_SERVER_RETRIES = 3
MAX_RATE_RETRIES = 5
MAX_WAIT_SECONDS = 300
DEFAULT_PARK_SECONDS = 3600
FRAMING_TOKENS = 64
FAILURES_BEFORE_ESCALATING = 2
# Cross-family stage-health demotion: judge each (stage, model) on its last
# STAGE_HEALTH_WINDOW outcomes once at least STAGE_HEALTH_MIN_SAMPLES exist (avoids
# demoting on a short cold-start streak while still reacting within a wave and
# recovering after a prompt or provider fix). Models below STAGE_HEALTH_THRESHOLD pass
# rate are tried last within their tier for that stage (demoted, never banned).
STAGE_HEALTH_WINDOW = 30
STAGE_HEALTH_MIN_SAMPLES = 12
STAGE_HEALTH_THRESHOLD = 0.40
SMOKE_PROMPT = "Reply with the single word OK."
SMOKE_MAX_TOKENS = 16
BATCH_POLL_SECONDS = 30
# Anthropic adaptive thinking shares max_tokens with visible text without honoring a small budget; reserve this
# floor above max_tokens whenever an Anthropic candidate enables thinking so multi-file specs are not cut off.
ADAPTIVE_THINKING_RESERVE = 16_384
# Stages whose replies must be valid JSON objects; Gemini constrains decoding with response_mime_type.
JSON_STAGES = frozenset({"spec", "generator", "dev_eval", "heldout_gen", "validation_gen", "coverage"})


@dataclass(frozen=True)
class Candidate:
    lane: str
    model: str
    thinking: int = 0
    mode: str = "standard"


def thinking_headroom(lane: Lane, candidate: Candidate) -> int:
    """Tokens added above max_tokens so thinking does not steal the visible reply budget."""
    if candidate.thinking <= 0:
        return 0
    if lane.provider == "anthropic":
        return max(candidate.thinking, ADAPTIVE_THINKING_RESERVE)
    return candidate.thinking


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
    truncated: bool = False


class RouteError(RuntimeError):
    """No reply. The message holds fixed text only, never provider output."""


class LaneExhausted(RouteError):
    """A lane just ran out for good. Park the work; the next call skips the lane."""

    def __init__(self, lane: str, reason: str):
        super().__init__(f"lane {lane} exhausted: {reason}")
        self.lane, self.reason = lane, reason


class BatchPending(RouteError):
    """A submitted batch is not collected yet. The same call later picks it up again.

    An empty `batch_id` means the submit may have landed without telling us its id: the hold
    stays until someone checks the provider console and runs `p90 lanes reconcile`.
    """

    def __init__(self, lane: str, batch_id: str, hold: str = ""):
        if batch_id:
            message = f"batch {batch_id} on lane {lane} is not finished"
        else:
            message = (f"a batch submit on lane {lane} may have landed; hold {hold} stays. "
                       f"Check the provider console, then run: p90 lanes reconcile {hold}")
        super().__init__(message)
        self.lane, self.batch_id, self.hold = lane, batch_id, hold


class ReplyLost(RouteError):
    """The request went out and no reply came back, so it may be billed. The hold stays for
    `p90 lanes reconcile`, and this route call sends the request nowhere else."""

    def __init__(self, lane: str, hold: str):
        super().__init__(f"reply lost on lane {lane}; hold {hold} stays until reconciled")
        self.lane, self.hold = lane, hold


class BatchCollected(RouteError):
    """Another worker settled this batch between our lookup and our poll."""

    def __init__(self, hold: str):
        super().__init__(f"batch hold {hold} was collected by another worker")
        self.hold = hold


class NoOpenLane(RouteError):
    """`earliest_reset` is the soonest time a parked candidate lane opens again, if any is parked."""

    def __init__(
        self, task_kind: str, refused: list[tuple[str, str, str, str]], earliest_reset: datetime | None = None,
    ):
        self.task_kind, self.refused, self.earliest_reset = task_kind, refused, earliest_reset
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
    candidates = [c for tiers in cascade.values() for tier in tiers for c in tier]
    unknown = {c.lane for c in candidates} - set(cfg.lanes)
    if unknown:
        raise ConfigError(f"Cascade names unknown lanes: {sorted(unknown)}")
    for c in candidates:
        if c.mode not in ("standard", "batch") or (c.mode == "batch" and cfg.lanes[c.lane].provider not in BATCH_PROVIDERS):
            raise ConfigError(f"Cascade: mode {c.mode!r} is not available on lane {c.lane!r}")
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
        batch: tuple[Callable, Callable] = (sdk_providers.submit_batch, sdk_providers.poll_batch),
        batch_wait: float = 3600,
    ):
        self.cfg = cfg or load_lanes()
        self.env = os.environ if env is None else env
        self.key_values = self.cfg.secrets(self.env)
        self.cascade = cascade if cascade is not None else load_cascade(self.cfg)
        self.ledger = ledger or Ledger(secrets=self.key_values)
        self.caller, self.now, self.sleep, self.jitter = caller, now, sleep, jitter
        (self.submit, self.poll), self.batch_wait = batch, batch_wait

    def route(
        self, task_kind: str, prompt: str, max_tokens: int, prefer: str | None = None,
        *, family_id: str = "", stage: str = "", avoid: frozenset[str] = frozenset(),
        response_schema: dict | None = None,
    ) -> Result:
        """`prefer` (a lane id or a model) moves matches first; it cannot add a candidate. `avoid` (model families)
        drops every candidate of those families, so a reply a gate would refuse for its family is never bought.

        Within a family stage the same prompt gets the same paid reply back, so a stage rerun
        after a kill buys nothing twice. A runner that wants several samples puts the sample
        number in the prompt; a gate failure recorded with record_outcome drops the reply.
        """
        tiers = self.cascade.get(task_kind)
        if not tiers:
            raise RouteError(f"unknown task kind: {task_kind}")
        tier = tiers[self.tier_index(tiers, family_id, stage)]
        allowed = [c for c in tier if model_family(c.model) not in avoid]
        baseline = sorted(allowed, key=lambda c: prefer not in (c.lane, c.model))
        safe_stage = self.ledger.redact(stage) if stage else ""
        demoted = self._demoted_models(safe_stage) if safe_stage else {}
        candidates = sorted(
            baseline,
            key=lambda c: (prefer not in (c.lane, c.model), self.ledger.redact(c.model) in demoted),
        )
        refused: list[tuple[str, str, str, str]] = []
        if not candidates:
            raise NoOpenLane(task_kind, refused, None)
        key = self.request_key(prompt, max_tokens, family_id=family_id, stage=stage)
        for candidate in candidates if family_id and stage else ():
            kept = self.ledger.cached_reply(reply_key(key, candidate.model, candidate.thinking))
            if kept:
                return self._kept_result(kept)
        # A batch already submitted for this request is collected before any refusal is
        # checked, and the request is never sent anywhere else while it may still land.
        pending = self._pending_hold(key)
        if pending:
            hold_id, hold = pending
            try:
                result = self.collect(hold_id, refused)
            except BatchCollected:
                # Another worker settled it after our lookup; its reply is kept for this stage.
                kept = (
                    self.ledger.cached_reply(reply_key(key, hold["model"], int(hold.get("thinking") or 0)))
                    if family_id and stage else None
                )
                if not kept:
                    raise
                return self._kept_result(kept)
            if result:
                return result
            baseline = [c for c in baseline if (c.lane, c.model) != (hold["lane"], hold["model"])]
            candidates = [c for c in candidates if (c.lane, c.model) != (hold["lane"], hold["model"])]
        for candidate in candidates:
            try:
                result = self.attempt(
                    candidate, prompt, max_tokens, refused, family_id=family_id, stage=stage,
                    response_schema=response_schema,
                )
            except BatchPending:
                self._log_demotion(safe_stage, candidate, baseline, prefer, demoted)
                raise
            if result:
                self._log_demotion(safe_stage, candidate, baseline, prefer, demoted)
                return result
        raise NoOpenLane(task_kind, refused, self.earliest_reset({c.lane for c in candidates}))

    def _demoted_models(self, safe_stage: str) -> dict[str, tuple[int, int]]:
        """Models below STAGE_HEALTH_THRESHOLD on `safe_stage` with at least STAGE_HEALTH_MIN_SAMPLES outcomes."""
        health = stage_health(self.ledger, safe_stage, window=STAGE_HEALTH_WINDOW)
        return {
            model: (passed, total)
            for model, (passed, total) in health.items()
            if total >= STAGE_HEALTH_MIN_SAMPLES and (passed / total) < STAGE_HEALTH_THRESHOLD
        }

    def _log_demotion(
        self,
        safe_stage: str,
        chosen: Candidate,
        baseline: list[Candidate],
        prefer: str | None,
        demoted: dict[str, tuple[int, int]],
    ) -> None:
        if not demoted:
            return
        chosen_model = self.ledger.redact(chosen.model)
        if chosen_model in demoted:
            return
        chosen_pref = prefer not in (chosen.lane, chosen.model)
        seen: set[str] = set()
        for candidate in baseline:
            if candidate is chosen:
                break
            if (prefer not in (candidate.lane, candidate.model)) != chosen_pref:
                continue
            model = self.ledger.redact(candidate.model)
            if model in demoted and model not in seen:
                seen.add(model)
                passed, total = demoted[model]
                LOG.info(
                    "stage %s: demoted %s (pass rate %.1f%%, %d/%d samples); picked %s/%s",
                    safe_stage, model, (passed / total) * 100, passed, total, chosen.lane, chosen_model,
                )

    @staticmethod
    def _kept_result(kept: dict) -> Result:
        """A reply already paid for, returned again at no cost."""
        return Result(
            kept["text"], kept["lane"], kept["model"], Decimal(0), kept["tokens_in"], kept["tokens_out"],
            kept["tokens_thinking"], kept["request_id"], bool(kept.get("truncated", False)),
        )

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

    @staticmethod
    def request_key(prompt: str, max_tokens: int, *, family_id: str, stage: str) -> str:
        """One key per request on every lane, so a batch is never submitted twice. Also its custom_id."""
        return hashlib.sha256("\0".join((family_id, stage, str(max_tokens), prompt)).encode()).hexdigest()

    def _pending_hold(self, key: str) -> tuple[str, dict] | None:
        holds = self.ledger.state()["holds"].items()
        return next(((i, h) for i, h in holds if h.get("request_key") == key), None)

    def collect(self, hold_id: str, refused: list) -> Result | None:
        """Poll a submitted batch: the settled reply, None after a release, else BatchPending.

        Collecting sends nothing new, so an exhausted, parked or expired lane is still polled.
        """
        hold = self.ledger.state()["holds"].get(hold_id)
        if hold is None:
            raise BatchCollected(hold_id)
        lane, batch_id, key = self.cfg.lanes.get(hold["lane"]), hold.get("batch_id"), hold["request_key"]
        if lane is None or not batch_id:
            raise BatchPending(hold["lane"], "", hold_id)
        if any(not self.env.get(n) for n in (lane.key_env, lane.account_env) if n):
            raise BatchPending(lane.id, batch_id)
        deadline = self.now() + timedelta(seconds=self.batch_wait)
        retries = {"rate_limit": 0, "server": 0}
        while True:
            try:
                reply = self.poll(lane, batch_id, key, env=self.env)
            except ProviderError as error:
                if error.kind == "exhausted":
                    # A billing stop while polling says nothing about this batch, which may
                    # still bill: the hold stays and the request goes nowhere else.
                    raise BatchPending(lane.id, batch_id) from None
                if error.status == 404 or error.reason.startswith("batch item"):
                    # The item failed or the batch is gone: an errored item is not billed.
                    self.ledger.release(hold_id)
                    LOG.info("lane %s batch %s released: %s", lane.id, batch_id, error.reason)
                    refused.append((lane.id, hold["model"], error.kind, error.reason))
                    return None
                if error.status in (401, 403):
                    raise RouteError(
                        f"lane {lane.id} refused the key while collecting batch {batch_id}; the hold stays"
                    ) from None
                if self._wait_to_retry(lane, error, retries):
                    continue
                raise BatchPending(lane.id, batch_id) from None
            except Exception as exc:
                raise RouteError(f"{lane.id} poll failed: {type(exc).__name__}") from None
            if reply:
                kept = (
                    reply_key(key, hold["model"], int(hold.get("thinking") or 0))
                    if hold.get("family_id") and hold.get("stage") else ""
                )
                return self._settle(
                    hold_id, lane, hold["model"], "batch", reply, Decimal(hold["usd"]), batch_id, kept,
                )
            if self.now() >= deadline:
                raise BatchPending(lane.id, batch_id)
            self.sleep(BATCH_POLL_SECONDS)

    def worst_case(self, lane: Lane, model: str, prompt: str, output_cap: int, mode: str) -> Decimal:
        # A token is at least one byte, so the byte length bounds the input tokens.
        tokens_in = len(prompt.encode()) + FRAMING_TOKENS
        return self.cfg.cost(lane, model, tokens_in, output_cap, mode=mode, when=self.now())

    def attempt(
        self, candidate: Candidate, prompt: str, max_tokens: int, refused: list,
        *, family_id: str = "", stage: str = "", response_schema: dict | None = None,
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
        output_cap = max_tokens + thinking_headroom(lane, candidate)
        worst = self.worst_case(lane, model, prompt, output_cap, candidate.mode)
        meta = {"family_id": family_id, "stage": stage}
        # The key on a batch hold marks it as submitting before the submit goes out.
        key = self.request_key(prompt, max_tokens, **meta) if candidate.mode == "batch" else ""
        hold, why = self.ledger.reserve(
            lane, model, worst, now=self.now(), **meta,
            **({"request_key": key} if key else {}),
            **({"thinking": str(candidate.thinking)} if candidate.thinking else {}),
        )
        if why and why[0] == "pending":
            # Another worker holds this request: collect its batch, never submit it again.
            return self.collect(why[1], refused)
        if why:
            return no(*why)

        json_output = stage in JSON_STAGES or response_schema is not None
        schema_kw = {"response_schema": response_schema} if response_schema is not None else {}
        retries = {"rate_limit": 0, "server": 0}
        while True:
            try:
                if key:
                    batch_id = self.submit(
                        lane, model, prompt, output_cap=output_cap, thinking=candidate.thinking,
                        custom_id=key, env=self.env, json_output=json_output, **schema_kw,
                    )
                    self.ledger.annotate_hold(hold, batch_id=batch_id)
                    return self.collect(hold, refused)
                reply = self.caller(
                    lane, model, prompt, output_cap=output_cap, thinking=candidate.thinking,
                    env=self.env, secrets=self.key_values, json_output=json_output, **schema_kw,
                )
                break
            except ProviderError as error:
                if error.kind == "exhausted" and lane.kind == "free":
                    # A free quota comes back: park until the stated reset, else the next UTC day.
                    now = self.now()
                    until = now + timedelta(seconds=error.retry_after) if error.retry_after else (
                        datetime.combine(now.astimezone(timezone.utc).date() + timedelta(days=1), datetime.min.time(),
                                         tzinfo=timezone.utc))
                    self.ledger.park(lane.id, until, error.reason)
                    self.ledger.release(hold)
                    return no("parked", f"{error.reason}; parked until {until.isoformat()}")
                if error.kind == "exhausted":
                    self.ledger.mark_exhausted(lane.id, error.reason, now=self.now())
                    self.ledger.release(hold)
                    raise LaneExhausted(lane.id, error.reason) from None
                if key and error.kind not in ("client", "rate_limit", "usage_limit"):
                    # The submit may have landed: keep the hold, never submit this request again.
                    raise BatchPending(lane.id, "", hold) from None
                if error.kind == "usage_limit" or (
                    error.kind == "rate_limit" and (error.retry_after or 0) > MAX_WAIT_SECONDS
                ):
                    # Not billed: the provider refused before doing the work. Park the lane and let the next lane answer.
                    until = self.now() + timedelta(seconds=error.retry_after or DEFAULT_PARK_SECONDS)
                    self.ledger.park(lane.id, until, error.reason)
                    self.ledger.release(hold)
                    return no("parked", f"{error.kind}; parked until {until.isoformat()}")
                if error.kind == "timeout" and lane.kind == "subscription" and not error.maybe_billed:
                    # Subscription CLI with no per-call price: release the $0 hold and fall through to the next lane
                    # for this call without parking the lane, so cursor-cli stays immediately available.
                    self.ledger.release(hold)
                    return no("timeout", error.reason)
                if error.kind == "timeout" or error.maybe_billed:
                    # Sent and maybe billed: never resent, never released, never bought again
                    # from the next lane in this call. The caller decides when to try again.
                    raise ReplyLost(lane.id, hold) from None
                if not self._wait_to_retry(lane, error, retries):
                    self.ledger.release(hold)
                    return no(error.kind, error.reason)
            except RouteError:
                raise
            except Exception as exc:  # unknown outcome: keep the hold, drop the message
                raise RouteError(f"{lane.id} call failed: {type(exc).__name__}") from None
        kept = (
            reply_key(self.request_key(prompt, max_tokens, **meta), model, candidate.thinking)
            if family_id and stage else ""
        )
        return self._settle(hold, lane, model, candidate.mode, reply, worst, kept=kept)

    def _settle(
        self, hold: str, lane: Lane, model: str, mode: str, reply, worst: Decimal, batch_id: str = "",
        kept: str = "",
    ) -> Result:
        held = self.ledger.state()["holds"].get(hold, {})
        usage = (reply.tokens_in, reply.tokens_out, reply.tokens_thinking)
        # Priced on the day the hold was taken, so a reply landing after a price change keeps its price.
        priced = datetime.fromisoformat(held["ts"]) if held.get("ts") else self.now()
        # A paid reply without usage numbers is charged at the worst case.
        cost = self.cfg.cost(lane, model, *usage, mode=mode, when=priced) if any(usage) else worst
        if cost > worst:
            # The provider's own usage is what was billed, so it is recorded, never hidden; the
            # lane's next reserve then sees the overrun and refuses.
            LOG.warning("lane %s model %s: billed %s, above the hold of %s", lane.id, model, cost, worst)
        self.ledger.settle(
            hold, lane=lane.id, model=model, mode=mode, cost_usd=cost, tokens_in=reply.tokens_in,
            tokens_out=reply.tokens_out, tokens_thinking=reply.tokens_thinking, request_id=reply.request_id,
            ts=self.now(), family_id=held.get("family_id", ""), stage=held.get("stage", ""), batch_id=batch_id,
            over_hold=True,
        )
        if kept:
            self.ledger.store_reply(kept, {
                "text": reply.text, "lane": lane.id, "model": model, "family_id": held.get("family_id", ""),
                "stage": held.get("stage", ""), "tokens_in": reply.tokens_in, "tokens_out": reply.tokens_out,
                "tokens_thinking": reply.tokens_thinking, "request_id": reply.request_id,
                "truncated": reply.truncated,
            })
        return Result(reply.text, lane.id, model, cost, *usage, reply.request_id, truncated=reply.truncated)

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


MODEL_FAMILIES = (
    ("anthropic", ("claude", "haiku", "sonnet", "opus")), ("google", ("gemini", "gemma")),
    ("openai", ("gpt-oss",)), ("meta", ("llama",)), ("zai", ("glm",)), ("nvidia", ("nemotron",)),
    ("xai", ("grok",)), ("baidu", ("ernie", "baidu")),
)


def model_family(model: str) -> str:
    """Who trained a model, from its id: the held-out cases are never written by the spec author's family."""
    name = model.lower()
    return next((family for family, marks in MODEL_FAMILIES if any(mark in name for mark in marks)), "unknown")


def reply_key(request_key: str, model: str, thinking: int = 0) -> str:
    suffix = f"\0{thinking}" if thinking else ""
    return hashlib.sha256(f"{request_key}\0{model}{suffix}".encode()).hexdigest()


def route(task_kind: str, prompt: str, max_tokens: int, prefer: str | None = None, **context) -> Result:
    return Router().route(task_kind, prompt, max_tokens, prefer, **context)
