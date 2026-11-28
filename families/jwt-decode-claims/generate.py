#!/usr/bin/env python3
"""Deterministic generator for jwt-decode-claims (RFC 7519; RFC 7515 §7.1; throwaway HS256 key)."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "jwt-decode-claims"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc7519"
SOURCE_VERSION = "RFC 7519; RFC 7515 §7.1; RFC 4648 §5"
STANDARD_REF = "RFC 7519 §4; RFC 7515 §7.1"
LICENSE_STR = "MIT (synthetic generator; throwaway random HS256 key never stored)"

ISSUERS = ["https://auth.example.com", "https://sso.example.org", "https://id.example.net"]
AUDS = ["api.example.com", "billing.example.org", "admin.example.net"]
ROLES = ["reader", "editor", "auditor", "operator", "viewer"]


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _sign_hs256(rng: random.Random, header: dict[str, Any], payload: dict[str, Any]) -> str:
    h_seg = _b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    p_seg = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    throwaway_key = bytes(rng.getrandbits(8) for _ in range(32))
    sig = hmac.new(throwaway_key, signing_input, hashlib.sha256).digest()
    return f"{h_seg}.{p_seg}.{_b64url(sig)}"


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    base_ts = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        header = {"alg": "HS256", "typ": "JWT"}
        if rng.random() < 0.4:
            header["kid"] = f"k-{rng.randint(10, 999)}"
        iat = base_ts + rng.randint(0, 60_000_000)
        has_exp = rng.random() < 0.85
        payload: dict[str, Any] = {
            "iss": rng.choice(ISSUERS),
            "sub": f"user-{rng.randint(1000, 99999)}",
            "aud": rng.choice(AUDS),
            "iat": iat,
            "role": rng.choice(ROLES),
        }
        exp_utc = None
        if has_exp:
            exp = iat + rng.choice([900, 3600, 7200, 86400, 604800])
            payload["exp"] = exp
            exp_utc = dt.datetime.fromtimestamp(exp, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if rng.random() < 0.35:
            payload["scope"] = " ".join(rng.sample(["read:orders", "write:items", "read:audit", "read:users"], 2))

        token = _sign_hs256(rng, header, payload)
        rid = rng.randint(100, 99999)
        inp = {"context": f"Auth req={rid} Bearer {token[:24]}...", "jwt": token, "verify_signature": False}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if not has_exp else ("medium" if "scope" in payload else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected={"header": header, "payload": payload, "exp_utc": exp_utc},
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        rid = rng.randint(100, 99999)
        mode = rng.choice(["missing_jwt", "missing_verify_flag", "missing_both"])
        if mode == "missing_jwt":
            inp = {"context": f"Auth req={rid} header missing", "verify_signature": False}
            missing = ["jwt"]
        elif mode == "missing_verify_flag":
            tok = _sign_hs256(rng, {"alg": "HS256", "typ": "JWT"}, {"sub": f"u-{rid}", "iat": base_ts + rid})
            inp = {"context": f"Auth req={rid} Bearer token", "jwt": tok}
            missing = ["verify_signature"]
        else:
            inp = {"context": f"Auth req={rid} blank"}
            missing = ["jwt", "verify_signature"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
