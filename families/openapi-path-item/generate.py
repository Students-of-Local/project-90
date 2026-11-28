#!/usr/bin/env python3
"""Deterministic generator for openapi-path-item (OpenAPI 3.1.1)."""
from __future__ import annotations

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

FAMILY_ID = "openapi-path-item"
SOURCE_URL = "https://spec.openapis.org/oas/v3.1.1.html"
SOURCE_VERSION = "OpenAPI 3.1.1; openapi-spec-validator==0.9.0"
STANDARD_REF = "OpenAPI 3.1.1 Path Item Object"
LICENSE_STR = "MIT (synthetic generator + openapi-spec-validator Apache-2.0)"

RESOURCES = ["orders", "invoices", "customers", "tickets", "assets", "shipments", "projects", "devices", "reports", "alerts"]
QPARAMS = [("limit", "integer"), ("cursor", "string"), ("status", "string"), ("region", "string"), ("since", "string")]
BODY_FIELDS = [("title", "string"), ("amount", "number"), ("email", "string"), ("priority", "string"), ("quantity", "integer"), ("owner", "string")]


def _build_openapi_doc(
    method: str,
    path: str,
    params: list[tuple[str, str, bool, str]],
    body_req: list[tuple[str, str]],
    responses: list[str],
) -> dict[str, Any]:
    op: dict[str, Any] = {
        "summary": f"{method.upper()} {path}",
        "responses": {code: {"description": f"HTTP {code} response"} for code in responses},
    }
    if params:
        op["parameters"] = [
            {"name": n, "in": loc, "required": req, "schema": {"type": typ}}
            for n, loc, req, typ in params
        ]
    if body_req:
        op["requestBody"] = {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": [n for n, _ in body_req],
                        "properties": {n: {"type": t} for n, t in body_req},
                    }
                }
            },
        }
    return {
        "openapi": "3.1.1",
        "info": {"title": "Generated API", "version": "1.0.0"},
        "paths": {path: {method: op}},
    }


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    is_sealed = split == "sealed"
    res_pool = ["bookings", "ledgers", "accounts", "webhooks", "clusters", "policies", "metrics", "tokens", "pipelines", "tenants"] if is_sealed else RESOURCES
    qp_pool = [("pageSize", "integer"), ("pageToken", "string"), ("filter", "string"), ("zone", "string"), ("after", "string")] if is_sealed else QPARAMS
    bf_pool = [("label", "string"), ("budget", "number"), ("contact", "string"), ("tier", "string"), ("quota", "integer"), ("maintainer", "string")] if is_sealed else BODY_FIELDS
    ver_pool = ["v3", "v4"] if is_sealed else ["v1", "v2"]
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        res = rng.choice(res_pool)
        ver = rng.choice(ver_pool)
        method = rng.choice(["get", "post", "put", "patch", "delete"])
        has_id = method in ("put", "patch", "delete") or rng.random() < 0.55
        id_name = f"{res[:-1]}Key" if (is_sealed and res.endswith("s")) else (f"{res[:-1]}Id" if res.endswith("s") else "itemId")
        path = f"/{ver}/{res}/{{{id_name}}}" if has_id else f"/{ver}/{res}"

        params: list[tuple[str, str, bool, str]] = []
        if has_id:
            params.append((id_name, "path", True, "string"))
        if method == "get":
            for qn, qt in rng.sample(qp_pool, rng.choice([1, 2])):
                params.append((qn, "query", rng.choice([True, False]), qt))

        body_req: list[tuple[str, str]] = []
        if method in ("post", "put", "patch"):
            body_req = sorted(rng.sample(bf_pool, rng.choice([2, 3])))

        if method == "post":
            responses = sorted(["201", "400"] + (["409"] if rng.random() < 0.5 else []))
        elif method == "delete":
            responses = ["204", "404"]
        else:
            responses = sorted(["200", "404"] if has_id else ["200", "400"])

        # Realistic prose route specification
        parts = [f"Route {method.upper()} {path}." if is_sealed else f"Endpoint {method.upper()} {path}."]
        if params:
            p_desc = ", ".join(
                f"{n} ({loc}, {'required' if req else 'optional'} {typ})"
                for n, loc, req, typ in params
            )
            parts.append(f"Args: {p_desc}." if is_sealed else f"Params: {p_desc}.")
        if body_req:
            b_desc = ", ".join(f"{n}:{t}" for n, t in body_req)
            parts.append(f"Payload fields: {b_desc}." if is_sealed else f"JSON body requires: {b_desc}.")
        parts.append(f"Status codes: {', '.join(responses)}." if is_sealed else f"Responses: {', '.join(responses)}.")
        route_spec = " ".join(parts)

        doc = _build_openapi_doc(method, path, params, body_req, responses)
        if is_sealed:
            doc["info"] = {"title": f"Service {res.title()} Spec", "version": f"2.{rng.randint(1,9)}.0"}
            op_obj = doc["paths"][path][method]
            for rc in list(op_obj["responses"].keys()):
                op_obj["responses"][rc] = {"description": f"Status {rc} for {res}"}
        inp = {"context": f"Spec #{rng.randint(100, 99999)}" if is_sealed else f"API RFC #{rng.randint(100, 99999)}", "route_spec": route_spec, "openapi_version": "3.1.1"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if (params and body_req) else ("medium" if (params or body_req) else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=doc,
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
        mode = rng.choice(["missing_spec", "missing_ver", "missing_both"])
        if mode == "missing_spec":
            inp = {"context": f"API RFC #{rid} TBD", "openapi_version": "3.1.1"}
            missing = ["route_spec"]
        elif mode == "missing_ver":
            inp = {"context": f"API RFC #{rid}", "route_spec": f"Endpoint GET /v1/{rng.choice(RESOURCES)}. Responses: 200."}
            missing = ["openapi_version"]
        else:
            inp = {"context": f"API RFC #{rid} blank"}
            missing = ["openapi_version", "route_spec"]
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
