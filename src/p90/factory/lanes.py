"""Lanes: where the factory may spend, at what price, and when it must stop.

Money is `Decimal` throughout so a budget boundary is exact. Keys are never part of the
configuration; a lane only names the environment variable that holds one.
"""
from __future__ import annotations

import os
import tomllib
import urllib.parse
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from p90.schema import repo_root

KINDS = ("free", "credit", "subscription")
CLI_PROVIDERS = ("cursor-cli",)
# The Claude CLI may not be used by the factory (owner, 2026-12-01).
# claude-1 (P90_CLAUDE_1_KEY) and synthetic (P90_SYNTHETIC_KEY) were removed from the factory (owner, 2026-12-02).
# claude-2 (P90_CLAUDE_2_KEY) and gemini-1 (P90_GEMINI_1_KEY) were removed from the factory (owner, 2026-12-05).
# Anthropic API lanes are restricted to prepaid credit lanes with an explicit positive budget_usd;
# paid Anthropic plans/subscriptions stay refused (owner, 2026-12-01).
FORBIDDEN_PROVIDERS = ("claude-cli",)
FORBIDDEN_LANES = ("claude-1", "claude-2", "gemini-1", "synthetic")
FORBIDDEN_KEY_ENVS = ("P90_CLAUDE_1_KEY", "P90_CLAUDE_2_KEY", "P90_GEMINI_1_KEY", "P90_SYNTHETIC_KEY")
CREDIT_ONLY_PROVIDERS = ("anthropic",)
PROVIDERS = ("anthropic", "gemini", "openai", *CLI_PROVIDERS)
MILLION = Decimal(1_000_000)


class ConfigError(ValueError):
    """The lane configuration is unsafe or incomplete."""


@dataclass(frozen=True)
class Price:
    effective_from: date
    input: Decimal
    output: Decimal
    batch_input: Decimal
    batch_output: Decimal
    long_prompt_over: int | None = None
    long_input: Decimal | None = None
    long_output: Decimal | None = None
    long_batch_input: Decimal | None = None
    long_batch_output: Decimal | None = None

    def rates(self, tokens_in: int, mode: str) -> tuple[Decimal, Decimal]:
        """(input, output) USD per 1M tokens; a long prompt moves the whole call up a tier."""
        if mode not in ("standard", "batch"):
            raise ValueError(f"Unknown mode: {mode!r}")
        prefix = "batch_" if mode == "batch" else ""
        if self.long_prompt_over is not None and tokens_in > self.long_prompt_over:
            prefix = "long_" + prefix
        return getattr(self, prefix + "input"), getattr(self, prefix + "output")


@dataclass(frozen=True)
class Lane:
    id: str
    provider: str
    kind: str
    models: tuple[str, ...]
    base_url: str = ""
    key_env: str = ""
    account_env: str = ""
    budget_usd: Decimal = Decimal(0)
    not_after: datetime | None = None
    enabled: bool = True
    label: str = ""  # the name the live board shows

    @property
    def free_models_only(self) -> bool:
        # Tied to the host, not the lane id, so renaming a lane cannot drop the rule.
        return (urllib.parse.urlsplit(self.base_url).hostname or "").endswith("openrouter.ai")


# The factory process also holds the hub's bearers, so they are redacted and kept out of commits too.
HUB_TOKEN_ENVS = ("P90_ADMIN_TOKEN", "P90_WEBHOOK_TOKEN")
# Every factory git call: model code that reached git's config or hooks still cannot make git run a command.
GIT_SAFE = ("-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgSign=false")


@dataclass(frozen=True)
class LaneConfig:
    lanes: dict[str, Lane]
    prices: dict[str, tuple[Price, ...]]

    def secrets(self, env: Mapping[str, str]) -> tuple[str, ...]:
        """Every key, account and hub token value in `env`, so writers and errors can redact them."""
        names = [n for lane in self.lanes.values() for n in (lane.key_env, lane.account_env) if n]
        names += HUB_TOKEN_ENVS
        names += [k for k in env if k.startswith("P90_") and k.endswith(("_KEY", "_TOKEN"))]
        seen: set[str] = set()
        values: list[str] = []
        for n in names:
            if n in seen:
                continue
            seen.add(n)
            value = env.get(n, "")
            if len(value) >= 6:
                values.append(value)
        return tuple(values)

    def price(self, model: str, when: datetime) -> Price:
        """The newest price in effect on `when` (UTC date), else the earliest known one."""
        rows = self.prices.get(model)
        if not rows:
            raise ConfigError(f"No price for model {model!r}.")
        day = when.astimezone(timezone.utc).date()
        current = [row for row in rows if row.effective_from <= day]
        return current[-1] if current else rows[0]

    def cost(
        self,
        lane: Lane,
        model: str,
        tokens_in: int,
        tokens_out: int,
        tokens_thinking: int = 0,
        *,
        mode: str = "standard",
        when: datetime,
    ) -> Decimal:
        if lane.kind != "credit":
            return Decimal(0)
        rate_in, rate_out = self.price(model, when).rates(tokens_in, mode)
        return (tokens_in * rate_in + (tokens_out + tokens_thinking) * rate_out) / MILLION


def removed_reason(lane: Lane) -> str | None:
    """Why `lane` may not run because it, or the key it uses, was removed from the factory, else None."""
    if lane.id in FORBIDDEN_LANES:
        return f"lane {lane.id!r} was removed from the factory"
    if lane.key_env in FORBIDDEN_KEY_ENVS:
        return f"lane {lane.id!r} uses {lane.key_env}, a key that was removed from the factory"
    return None


def refusal(
    lane: Lane, model: str, *, committed: Decimal, worst: Decimal, now: datetime
) -> tuple[str, str] | None:
    """(code, reason) when this call must not be made, else None. `committed` is spent plus held."""
    if removed := removed_reason(lane):
        return "disabled", removed
    if lane.provider in CREDIT_ONLY_PROVIDERS and lane.kind != "credit":
        return "disabled", f"provider {lane.provider!r} is restricted to prepaid credit lanes"
    if not lane.enabled:
        return "disabled", "lane is disabled"
    if lane.not_after is not None and now >= lane.not_after:
        return "expired", f"lane expired at {lane.not_after.isoformat()}"
    if lane.free_models_only and not model.endswith(":free"):
        return "not_free", f"free-only lane: model {model!r} does not end in ':free'"
    if model not in lane.models:
        return "model", f"model {model!r} is not allowed on this lane"
    if committed + worst > lane.budget_usd:
        return "budget", f"{committed:.4f} committed + {worst:.4f} worst case > {lane.budget_usd:.2f} budget"
    return None


# Field types a hand edit must keep. TOML reads an integer amount as int, so money accepts int too.
MONEY = (Decimal, int)
LANE_TYPES = {
    "provider": str, "kind": str, "models": list, "base_url": str, "key_env": str, "account_env": str,
    "budget_usd": MONEY, "not_after": datetime, "enabled": bool, "label": str,
}
PRICE_TYPES = {"effective_from": date, "long_prompt_over": int}


def _typed(where: str, row: dict, types: dict, default: tuple) -> dict:
    """Refuse a value of the wrong type with a clear message, and turn int money into Decimal."""
    out = {}
    for name, value in row.items():
        want = types.get(name, default)
        if not want:
            raise ConfigError(f"{where}: unknown field {name!r}.")
        # bool is an int in Python, and datetime is a date; neither may stand in for the other.
        wrong = isinstance(value, bool) and want is not bool or (want is date and isinstance(value, datetime))
        if wrong or not isinstance(value, want):
            raise ConfigError(f"{where}: {name} has the wrong type ({type(value).__name__}).")
        out[name] = Decimal(value) if want in (MONEY, default) and isinstance(value, int) else value
    return out


def _price(model: str, row: dict) -> Price:
    row = _typed(f"Price for {model!r}", row, PRICE_TYPES, MONEY)
    try:
        price = Price(**row)
    except TypeError as exc:
        raise ConfigError(f"Bad price row for {model!r}: {exc}") from None
    long_fields = ("long_input", "long_output", "long_batch_input", "long_batch_output")
    if price.long_prompt_over is not None and any(getattr(price, f) is None for f in long_fields):
        raise ConfigError(f"Price for {model!r} has a long-prompt tier with a rate missing.")
    return price


def _lane(lane_id: str, row: dict) -> Lane:
    row = _typed(f"Lane {lane_id!r}", row, LANE_TYPES, ())
    if not all(isinstance(model, str) for model in row.get("models", ())):
        raise ConfigError(f"Lane {lane_id!r}: models must be a list of strings.")
    try:
        lane = Lane(id=lane_id, **{**row, "models": tuple(row["models"])})
    except (KeyError, TypeError) as exc:
        raise ConfigError(f"Bad lane {lane_id!r}: {exc}") from None
    if removed := removed_reason(lane):
        raise ConfigError(f"{removed[0].upper()}{removed[1:]} (owner, 2026-12-05).")
    if lane.provider in FORBIDDEN_PROVIDERS:
        raise ConfigError(f"Lane {lane_id!r}: the Claude CLI may not be used by the factory (owner, 2026-12-01).")
    if lane.provider in CREDIT_ONLY_PROVIDERS and (lane.kind != "credit" or lane.budget_usd <= 0):
        raise ConfigError(
            f"Lane {lane_id!r}: provider {lane.provider!r} may only use prepaid credit lanes with a positive budget."
        )
    if lane.kind not in KINDS or lane.provider not in PROVIDERS:
        raise ConfigError(f"Lane {lane_id!r} has an unknown kind or provider.")
    if lane.not_after is not None and (
        not isinstance(lane.not_after, datetime) or lane.not_after.tzinfo is None
    ):
        raise ConfigError(f"Lane {lane_id!r}: not_after must be a timestamp with a timezone.")
    if lane.provider not in CLI_PROVIDERS and not (lane.base_url.startswith("https://") and lane.key_env):
        raise ConfigError(f"Lane {lane_id!r} needs an https base_url and a key_env.")
    if lane.free_models_only and any(not model.endswith(":free") for model in lane.models):
        raise ConfigError(f"Lane {lane_id!r} is free-only, so every model must end in ':free'.")
    if lane.budget_usd < 0 or (lane.kind != "credit" and lane.budget_usd):
        raise ConfigError(f"Lane {lane_id!r}: only a credit lane takes a budget, and never a negative one.")
    return lane


def default_config_path() -> Path:
    return repo_root() / "config" / "lanes.toml"


def load_lanes(path: Path | None = None) -> LaneConfig:
    with open(path or default_config_path(), "rb") as handle:
        data = tomllib.load(handle, parse_float=Decimal)
    lanes = {lane_id: _lane(lane_id, row) for lane_id, row in data.get("lanes", {}).items()}
    prices = {
        model: tuple(sorted((_price(model, row) for row in rows), key=lambda p: p.effective_from))
        for model, rows in data.get("prices", {}).items()
    }
    for lane in lanes.values():
        unpriced = [m for m in lane.models if m not in prices] if lane.kind == "credit" else []
        if unpriced:
            raise ConfigError(f"Credit lane {lane.id!r} has models without a price: {unpriced}")
    return LaneConfig(lanes, prices)


def key_free_env(secrets: tuple[str, ...], env: Mapping[str, str] | None = None) -> dict[str, str]:
    """`env` (default this process's) minus every variable holding a lane key, account or hub token value, with
    pathspecs read literally: for git, and for gh, which keeps its own GH_TOKEN, GITHUB_TOKEN or config."""
    source = os.environ if env is None else env
    return {**{k: v for k, v in source.items() if not any(value in v for value in secrets)}, "GIT_LITERAL_PATHSPECS": "1"}


def git_env() -> dict[str, str]:
    """key_free_env for the default lanes config; with no config to read, every P90_ variable goes too."""
    try:
        return key_free_env(load_lanes().secrets(os.environ))
    except (OSError, ConfigError):
        return {k: v for k, v in key_free_env(()).items() if not k.startswith("P90_")}
